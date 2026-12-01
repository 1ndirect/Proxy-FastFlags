"""Local HTTPS proxy that serves modified Roblox client settings."""

import ssl
import socket
import select
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import subprocess
import platform
from datetime import datetime
from datetime import timedelta
from datetime import timezone
import time
import os
import threading
from concurrent.futures import ThreadPoolExecutor

from .windivert import WinDivertInterceptor


class ProxySettings:
    """Lightweight HTTPS proxy for intercepting Roblox settings requests"""
    
    def __init__(self):
        self.port = 8443
        self.running = False
        self.stop_requested = False
        self.intercepted_count = 0
        self.passthrough_count = 0
        self.logs = []
        self.max_logs = 200
        self.log_mutex = threading.Lock()
        # Collapse identical retry storms so they cannot flood the UI.
        self._last_log_entry = None
        self._last_log_at = 0.0
        self.server_thread = None
        self.server_socket = None
        self.ca_cert_path = ""
        self.ca_key_path = ""
        self.json_path = ""
        self.connections = []
        self.thread_pool = None
        self.interceptor = WinDivertInterceptor(self.port)
        self._real_server_ip = None  # Cached real IP resolved before hosts redirect
        self.on_client_version_callback = None  # Called when /client-version/ is seen
        
    def generate_ca_cert(self, cert_path, key_path):
        """Generate a self-signed CA certificate and key pair using cryptography lib"""
        try:
            # Generate RSA key
            key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=4096,
            )
            
            # Build subject/issuer (self-signed, so same)
            subject = issuer = x509.Name([
                x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "lumyna.cc"),
                x509.NameAttribute(NameOID.COMMON_NAME, "Diversion Root CA"),
            ])
            
            now = datetime.now(timezone.utc)
            cert = (
                x509.CertificateBuilder()
                .subject_name(subject)
                .issuer_name(issuer)
                .public_key(key.public_key())
                .serial_number(int(time.time() * 1000))
                .not_valid_before(now)
                .not_valid_after(now + timedelta(days=5 * 365))
                .add_extension(
                    x509.BasicConstraints(ca=True, path_length=None), critical=True,
                )
                .add_extension(
                    x509.KeyUsage(
                        digital_signature=False, key_encipherment=False,
                        content_commitment=False, data_encipherment=False,
                        key_agreement=False, key_cert_sign=True, crl_sign=True,
                        encipher_only=False, decipher_only=False,
                    ), critical=True,
                )
                .sign(key, hashes.SHA256())
            )
            
            # Save certificate
            with open(cert_path, "wb") as f:
                f.write(cert.public_bytes(serialization.Encoding.PEM))
            
            # Save key
            with open(key_path, "wb") as f:
                f.write(key.private_bytes(
                    encoding=serialization.Encoding.PEM,
                    format=serialization.PrivateFormat.TraditionalOpenSSL,
                    encryption_algorithm=serialization.NoEncryption(),
                ))
            
            return True, "CA certificate generated successfully!"
        except Exception as e:
            return False, f"Failed to generate CA certificate: {str(e)}"
    
    def install_ca_cert_windows(self, cert_path):
        """Install CA certificate into Windows Local Machine trusted root store"""
        if platform.system() != "Windows":
            return False, "Certificate installation is only supported on Windows"
        
        if not os.path.exists(cert_path):
            return False, f"Certificate file not found: {cert_path}"
        
        try:
            # Install to Local Machine Root store (not current user)
            result = subprocess.run(
                ['certutil', '-addstore', '-f', 'Root', cert_path],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            if result.returncode == 0 or "succeeded" in result.stdout.lower():
                return True, "Certificate installed to Machine Root store successfully!"
            else:
                error_msg = result.stderr or result.stdout or "Unknown error"
                if "Access is denied" in error_msg or "access denied" in error_msg.lower():
                    return False, "Access denied. Please run the application as Administrator and try again."
                else:
                    return False, f"Installation failed: {error_msg}"
                    
        except Exception as e:
            return False, f"Error installing certificate: {str(e)}"
    
    
    def add_log(self, entry):
        """Add a log entry without letting identical retry storms flood the UI."""
        now = time.monotonic()
        with self.log_mutex:
            if entry == self._last_log_entry and (now - self._last_log_at) < 1.0:
                return
            self._last_log_entry = entry
            self._last_log_at = now
            if len(self.logs) >= self.max_logs:
                self.logs.pop(0)
            self.logs.append(entry)

    def get_logs(self):
        """Get all log entries (thread-safe)"""
        with self.log_mutex:
            return self.logs.copy()
    
    def clear_logs(self):
        """Clear all log entries (thread-safe)"""
        with self.log_mutex:
            self.logs.clear()
    
    # Roblox domains we redirect via hosts file
    INTERCEPT_DOMAINS = [
        "clientsettingscdn.roblox.com",
    ]
    HOSTS_MARKER = "# Anti Flag Proxy"
    HOSTS_PATH = r"C:\Windows\System32\drivers\etc\hosts"
    
    def _add_hosts_entries(self):
        """Add DNS redirect entries to Windows hosts file"""
        try:
            # Read current hosts file
            with open(self.HOSTS_PATH, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Remove any existing entries
            lines = [l for l in content.splitlines() if self.HOSTS_MARKER not in l]
            
            # Add our entries
            for domain in self.INTERCEPT_DOMAINS:
                lines.append(f"127.0.0.1 {domain} {self.HOSTS_MARKER}")
            
            with open(self.HOSTS_PATH, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
            
            # Flush DNS cache (double flush for reliability)
            subprocess.run(['ipconfig', '/flushdns'], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
            subprocess.run(['netsh', 'interface', 'ip', 'delete', 'dnscache'], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
            time.sleep(0.1)  # Give OS time to propagate
            return True
        except Exception as e:
            print(f"Error modifying hosts file: {e}")
            return False
    
    def _remove_hosts_entries(self):
        """Remove our DNS redirect entries from hosts file"""
        try:
            with open(self.HOSTS_PATH, 'r', encoding='utf-8') as f:
                content = f.read()
            
            lines = [l for l in content.splitlines() if self.HOSTS_MARKER not in l]
            
            with open(self.HOSTS_PATH, 'w', encoding='utf-8') as f:
                f.write('\n'.join(lines) + '\n')
            
            subprocess.run(['ipconfig', '/flushdns'], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception as e:
            print(f"Error restoring hosts file: {e}")
    
    def start(self, port, json_path, ca_cert_path, ca_key_path, fallback_dns="1.1.1.1"):
        """Start the proxy server using hosts-file DNS redirect"""
        if self.running:
            return False, "Network Capture is already active"
        
        self.port = 443  # Must be 443 - hosts file can only redirect IP, not port
        self.json_path = json_path
        self.ca_cert_path = ca_cert_path
        self.ca_key_path = ca_key_path
        self.stop_requested = False
        self.intercepted_count = 0
        self.passthrough_count = 0
        
        if not ca_cert_path or not ca_key_path or not os.path.exists(ca_cert_path) or not os.path.exists(ca_key_path):
            return False, "CA certificate and key are required. Generate them first."
        
        # Generate leaf cert for Roblox domains
        cert_pem, key_pem = self._generate_leaf_cert("clientsettingscdn.roblox.com",
                                                       extra_sans=self.INTERCEPT_DOMAINS)
        if not cert_pem or not key_pem:
            return False, "Failed to generate leaf certificate"
        
        # Save leaf cert/key for TLS server
        import tempfile
        try:
            self._leaf_cert_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pem', mode='wb')
            self._leaf_cert_file.write(cert_pem if isinstance(cert_pem, bytes) else cert_pem.encode())
            self._leaf_cert_file.close()
            
            self._leaf_key_file = tempfile.NamedTemporaryFile(delete=False, suffix='.pem', mode='wb')
            self._leaf_key_file.write(key_pem if isinstance(key_pem, bytes) else key_pem.encode())
            self._leaf_key_file.close()
        except Exception as e:
            return False, f"Failed to create temp cert files: {e}"
        
        # A previous crash can leave the hosts redirect behind. Clear it before
        # resolving the upstream address, otherwise DNS returns 127.0.0.1.
        self._remove_hosts_entries()
        time.sleep(0.25)

        # Resolve the upstream address before enabling a new redirect.
        self._real_server_ip = self._resolve_real_server_ip(fallback_dns)
        if self._real_server_ip:
            self.add_log(f"[SYSTEM] Resolved real server IP: {self._real_server_ip}")
        else:
            # Do not enter capture mode if passthrough traffic cannot be forwarded.
            self.add_log("[ERROR] Capture was not started: real server IP could not be resolved")
            for attr in ('_leaf_cert_file', '_leaf_key_file'):
                try:
                    f = getattr(self, attr, None)
                    if f and os.path.exists(f.name):
                        os.unlink(f.name)
                except Exception:
                    pass
            return False, (
                "Could not resolve the real clientsettingscdn.roblox.com IP. "
                "Capture was not started to avoid forwarding failures."
            )

        # Start TLS proxy server FIRST (bind before DNS redirect to eliminate race window)
        self._server_ready = threading.Event()
        self.server_thread = threading.Thread(target=self._run_proxy, daemon=True)
        self.server_thread.start()
        
        # Wait for server to bind
        if not self._server_ready.wait(timeout=5.0):
            self.stop_requested = True
            return False, "Failed to start TLS server (bind timeout)"
        
        # NOW add hosts file entries (server is already listening)
        if not self._add_hosts_entries():
            self.stop_requested = True
            return False, "Failed to modify hosts file. Make sure the app is running as Administrator."
        
        self.add_log("[SYSTEM] Network Capture started - hosts file redirect active")
        return True, "Network Capture: Active"
    
    def _resolve_real_server_ip(self, fallback_dns="1.1.1.1"):
        """Resolve the real Roblox server IP, with fallback DNS if hosts file is already redirected"""
        try:
            real_ip = socket.getaddrinfo("clientsettingscdn.roblox.com", 443, socket.AF_INET)[0][4][0]
            if real_ip != "127.0.0.1":
                return real_ip
        except:
            pass
        
        # Hosts file already redirected or DNS failed - try fallback DNS via direct UDP query
        try:
            import struct
            # Build DNS query for clientsettingscdn.roblox.com
            domain = "clientsettingscdn.roblox.com"
            parts = domain.split('.')
            query = b'\xaa\xbb'  # Transaction ID
            query += b'\x01\x00'  # Flags: standard query, recursion desired
            query += b'\x00\x01'  # Questions: 1
            query += b'\x00\x00'  # Answers: 0
            query += b'\x00\x00'  # Authority: 0
            query += b'\x00\x00'  # Additional: 0
            for part in parts:
                query += bytes([len(part)]) + part.encode()
            query += b'\x00'      # End of name
            query += b'\x00\x01'  # Type: A
            query += b'\x00\x01'  # Class: IN
            
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(3.0)
            sock.sendto(query, (fallback_dns, 53))
            response, _ = sock.recvfrom(512)
            sock.close()
            
            # Parse response - skip header (12 bytes) and query section
            pos = 12
            # Skip query name
            while pos < len(response) and response[pos] != 0:
                pos += response[pos] + 1
            pos += 5  # Skip null byte + type (2) + class (2)
            
            # Read first answer
            if pos < len(response):
                # Skip name (may be pointer)
                if response[pos] & 0xC0 == 0xC0:
                    pos += 2
                else:
                    while pos < len(response) and response[pos] != 0:
                        pos += response[pos] + 1
                    pos += 1
                # Type (2) + Class (2) + TTL (4) + Data length (2)
                if pos + 10 <= len(response):
                    rtype = struct.unpack('!H', response[pos:pos+2])[0]
                    pos += 8  # Skip type + class + TTL
                    rdlength = struct.unpack('!H', response[pos:pos+2])[0]
                    pos += 2
                    if rtype == 1 and rdlength == 4 and pos + 4 <= len(response):
                        ip = '.'.join(str(b) for b in response[pos:pos+4])
                        self.add_log(f"[SYSTEM] DNS fallback ({fallback_dns}): resolved {ip}")
                        return ip
        except Exception as e:
            self.add_log(f"[WARN] DNS fallback failed: {e}")
        
        return None
    
    def stop(self):
        """Stop the proxy server and restore hosts file"""
        if not self.running:
            return False, "Network Capture is not active"
        
        self.stop_requested = True
        
        # Remove hosts file entries first
        self._remove_hosts_entries()
        
        # Connect to unblock the accept() call
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect(('127.0.0.1', self.port))
            s.close()
        except:
            pass
        
        # Wait for thread to finish
        if self.server_thread and self.server_thread.is_alive():
            self.server_thread.join(timeout=2.0)
        
        # Clean up temp cert files
        for attr in ('_leaf_cert_file', '_leaf_key_file'):
            try:
                f = getattr(self, attr, None)
                if f and os.path.exists(f.name):
                    os.unlink(f.name)
            except:
                pass
        
        self.running = False
        self.add_log("[SYSTEM] Network Capture stopped - hosts file restored")
        return True, "Network Capture: Stopped"
    
    def _generate_leaf_cert(self, hostname, extra_sans=None):
        """Generate a leaf certificate for a specific hostname signed by our CA"""
        try:
            # Load CA cert and key using cryptography
            with open(self.ca_cert_path, 'rb') as f:
                ca_cert = x509.load_pem_x509_certificate(f.read())
            with open(self.ca_key_path, 'rb') as f:
                ca_key = serialization.load_pem_private_key(f.read(), password=None)
            
            # Generate leaf key
            leaf_key = rsa.generate_private_key(
                public_exponent=65537,
                key_size=2048,
            )
            
            # Build SAN entries
            san_entries = [x509.DNSName(hostname)]
            if extra_sans:
                for d in extra_sans:
                    if d != hostname:
                        san_entries.append(x509.DNSName(d))
            
            now = datetime.now(timezone.utc)
            leaf_cert = (
                x509.CertificateBuilder()
                .subject_name(x509.Name([
                    x509.NameAttribute(NameOID.COMMON_NAME, hostname),
                ]))
                .issuer_name(ca_cert.subject)
                .public_key(leaf_key.public_key())
                .serial_number(int(time.time()))
                .not_valid_before(now)
                .not_valid_after(now + timedelta(days=365))
                .add_extension(
                    x509.SubjectAlternativeName(san_entries), critical=False,
                )
                .sign(ca_key, hashes.SHA256())
            )
            
            # Serialize to PEM
            cert_pem = leaf_cert.public_bytes(serialization.Encoding.PEM)
            key_pem = leaf_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption(),
            )
            
            return cert_pem, key_pem
        except Exception as e:
            print(f"Error generating leaf cert: {e}")
            return None, None
    
    def _run_proxy(self):
        """Main proxy server loop - direct TLS server on port 443"""
        self.running = True
        self.thread_pool = ThreadPoolExecutor(max_workers=32, thread_name_prefix="proxy")
        
        try:
            # Create SSL server context with our leaf cert
            ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ssl_context.set_alpn_protocols(['http/1.1'])  # Force HTTP/1.1, no h2
            ssl_context.load_cert_chain(
                certfile=self._leaf_cert_file.name,
                keyfile=self._leaf_key_file.name
            )
            
            # Create server socket
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind(('127.0.0.1', self.port))
            self.server_socket.listen(128)
            self.server_socket.settimeout(0.3)
            
            # Signal that server is ready (start() is waiting for this)
            if hasattr(self, '_server_ready'):
                self._server_ready.set()
            
            # Load JSON data
            json_body = ""
            if self.json_path and os.path.exists(self.json_path):
                with open(self.json_path, 'r', encoding='utf-8') as f:
                    json_body = f.read()
            
            print(f"[Proxy] TLS server listening on 127.0.0.1:{self.port}")
            
            while not self.stop_requested:
                try:
                    client_sock, client_addr = self.server_socket.accept()
                except socket.timeout:
                    continue
                
                if self.stop_requested:
                    client_sock.close()
                    break
                
                # Submit raw socket to thread pool - TLS handshake happens in the worker,
                # NOT on the accept thread. This prevents slow/failing handshakes from
                # blocking new connections (the root cause of /settings/application/ skips).
                self.thread_pool.submit(self._handshake_and_handle, ssl_context, client_sock, client_addr, json_body)
            
        except Exception as e:
            print(f"Proxy server error: {e}")
            self.add_log(f"[ERROR] Proxy server error: {e}")
        finally:
            if self.server_socket:
                self.server_socket.close()
            if self.thread_pool:
                self.thread_pool.shutdown(wait=False)
                self.thread_pool = None
            self.running = False
    
    def _handshake_and_handle(self, ssl_context, client_sock, client_addr, json_body):
        """Perform TLS handshake in the worker thread, then handle the connection.
        This keeps the accept loop free to accept new connections immediately."""
        try:
            client_sock.settimeout(5.0)  # Max 5s for TLS handshake
            ssl_sock = ssl_context.wrap_socket(client_sock, server_side=True)
            self._handle_client(ssl_sock, client_addr, json_body)
        except ssl.SSLError as e:
            self.add_log(f"[HANDSHAKE_FAIL] TLS handshake failed: {e}")
            try: client_sock.close()
            except: pass
        except OSError:
            # Connection reset during handshake - normal, don't log
            try: client_sock.close()
            except: pass
        except Exception as e:
            self.add_log(f"[ERROR] Connection error: {e}")
            try: client_sock.close()
            except: pass

    def _handle_client(self, ssl_sock, client_addr, json_body):
        """Handle a client connection - already TLS-unwrapped, with keep-alive support"""
        try:
            keep_alive = True
            while keep_alive and not self.stop_requested:
                # Read HTTP request from the decrypted TLS stream
                ssl_sock.settimeout(30.0)  # Keep-alive idle timeout
                request_data = b""
                try:
                    while True:
                        chunk = ssl_sock.recv(4096)
                        if not chunk:
                            return  # Client closed connection
                        request_data += chunk
                        if b"\r\n\r\n" in request_data:
                            break
                except socket.timeout:
                    return  # Keep-alive timeout - close gracefully
                
                if not request_data:
                    return
                
                req_text = request_data.decode('utf-8', errors='ignore')
                lines = req_text.split('\r\n')
                first_line = lines[0] if lines else ""
                parts = first_line.split(' ')
                method = parts[0] if parts else "GET"
                url = parts[1] if len(parts) > 1 else "/"
                
                # Extract Host header and check Connection header
                hostname = "clientsettingscdn.roblox.com"
                connection_header = "keep-alive"
                for line in lines[1:]:
                    lower_line = line.lower()
                    if lower_line.startswith("host:"):
                        hostname = line.split(":", 1)[1].strip()
                    elif lower_line.startswith("connection:"):
                        connection_header = line.split(":", 1)[1].strip().lower()
                
                # Respect client's Connection header
                if connection_header == "close":
                    keep_alive = False
                
                self.add_log(f"[DEBUG] {method} {hostname}{url}")
                
                # Route based on URL
                if "/settings/application/" in url or "/settings-compressed/application/" in url:
                    self._serve_settings_response(ssl_sock, json_body, url, method, hostname, keep_alive)
                else:
                    # Forward non-settings requests to the real server using cached IP
                    self.passthrough_count += 1
                    
                    # Trigger cacert protection when /client-version/ is seen
                    if "/client-version/" in url and self.on_client_version_callback:
                        try:
                            self.on_client_version_callback()
                        except:
                            pass
                    
                    if not self._real_server_ip:
                        # No cached IP - return 503 so Roblox retries against real server
                        error_body = b'{"error":"Service Unavailable"}'
                        response = (
                            b"HTTP/1.1 503 Service Unavailable\r\n"
                            + f"Content-Length: {len(error_body)}\r\n".encode()
                            + b"Content-Type: application/json\r\n"
                            + b"Connection: close\r\n"
                            + b"\r\n"
                            + error_body
                        )
                        ssl_sock.sendall(response)
                        self.add_log(f"[ERROR] {method} {hostname}{url} - cannot forward, no real server IP")
                        return
                    try:
                        real_hostname = "clientsettingscdn.roblox.com"
                        real_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        real_sock.settimeout(10.0)
                        real_sock.connect((self._real_server_ip, 443))
                        real_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                        real_ctx.check_hostname = False
                        real_ctx.verify_mode = ssl.CERT_NONE
                        real_ctx.set_alpn_protocols(['http/1.1'])
                        real_ssl = real_ctx.wrap_socket(real_sock, server_hostname=real_hostname)
                        real_ssl.sendall(request_data)
                        
                        response = b""
                        real_ssl.settimeout(5.0)
                        while True:
                            try:
                                chunk = real_ssl.recv(8192)
                                if not chunk:
                                    break
                                response += chunk
                            except:
                                break
                        
                        if response:
                            ssl_sock.sendall(response)
                        real_ssl.close()
                        real_sock.close()
                        self.add_log(f"[FORWARD] {method} {hostname}{url}")
                    except Exception as fwd_err:
                        # If forwarding fails, serve 503 instead of fake 200
                        error_body = b'{"error":"Service Unavailable"}'
                        response = (
                            b"HTTP/1.1 503 Service Unavailable\r\n"
                            + f"Content-Length: {len(error_body)}\r\n".encode()
                            + b"Content-Type: application/json\r\n"
                            + b"Connection: close\r\n"
                            + b"\r\n"
                            + error_body
                        )
                        ssl_sock.sendall(response)
                        self.add_log(f"[FORWARD_FAIL] {method} {hostname}{url} -> {fwd_err}")
                        return  # Close connection after forward failure
        except ConnectionResetError:
            pass  # WinError 10054 - client disconnected, totally normal
        except OSError as e:
            if e.winerror == 10054 or e.winerror == 10053:
                pass  # Connection reset/aborted by peer - normal
            else:
                self.add_log(f"[ERROR] {e}")
        except Exception as e:
            self.add_log(f"[ERROR] {e}")
        finally:
            try:
                ssl_sock.close()
            except:
                pass
    
    def _extract_sni(self, sock):
        """Extract SNI hostname from TLS ClientHello without consuming data"""
        try:
            data = sock.recv(4096, socket.MSG_PEEK)
            if len(data) < 5 or data[0] != 0x16:  # Not TLS handshake
                return None
            # Parse TLS record
            pos = 5  # Skip TLS record header
            if pos >= len(data) or data[pos] != 0x01:  # Not ClientHello
                return None
            pos += 4  # Skip handshake header
            pos += 2  # Skip client version
            pos += 32  # Skip random
            if pos >= len(data):
                return None
            session_len = data[pos]
            pos += 1 + session_len
            if pos + 2 > len(data):
                return None
            cipher_len = int.from_bytes(data[pos:pos+2], 'big')
            pos += 2 + cipher_len
            if pos >= len(data):
                return None
            comp_len = data[pos]
            pos += 1 + comp_len
            # Extensions
            if pos + 2 > len(data):
                return None
            ext_len = int.from_bytes(data[pos:pos+2], 'big')
            pos += 2
            end = pos + ext_len
            while pos + 4 < end and pos < len(data):
                ext_type = int.from_bytes(data[pos:pos+2], 'big')
                ext_data_len = int.from_bytes(data[pos+2:pos+4], 'big')
                pos += 4
                if ext_type == 0x0000:  # SNI extension
                    if pos + 2 < len(data):
                        sni_pos = pos + 2
                        if sni_pos < len(data) and data[sni_pos] == 0x00:  # Host name type
                            if sni_pos + 3 < len(data):
                                name_len = int.from_bytes(data[sni_pos+1:sni_pos+3], 'big')
                                if sni_pos + 3 + name_len <= len(data):
                                    return data[sni_pos+3:sni_pos+3+name_len].decode('ascii')
                pos += ext_data_len
        except:
            pass
        return None
    
    def _handle_mitm(self, client_sock, hostname, orig_addr, orig_port, json_body):
        """MITM a TLS connection: terminate TLS, inspect HTTP, serve modified content or tunnel"""
        try:
            # Generate leaf cert for this hostname
            cert_pem, key_pem = self._generate_leaf_cert(hostname)
            if not cert_pem or not key_pem:
                self._tunnel_to_original(client_sock, orig_addr, orig_port)
                return
            
            import tempfile
            cert_path = None
            key_path = None
            
            try:
                with tempfile.NamedTemporaryFile(delete=False, suffix='.pem', mode='wb') as f:
                    f.write(cert_pem if isinstance(cert_pem, bytes) else cert_pem.encode())
                    cert_path = f.name
                with tempfile.NamedTemporaryFile(delete=False, suffix='.pem', mode='wb') as f:
                    f.write(key_pem if isinstance(key_pem, bytes) else key_pem.encode())
                    key_path = f.name
                
                # Create SSL context and wrap client socket (force HTTP/1.1, no h2)
                ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ssl_context.set_alpn_protocols(['http/1.1'])
                ssl_context.load_cert_chain(certfile=cert_path, keyfile=key_path)
                ssl_sock = ssl_context.wrap_socket(client_sock, server_side=True)
                
                # Read HTTP request from decrypted stream
                ssl_sock.settimeout(3.0)
                request_data = b""
                try:
                    while True:
                        chunk = ssl_sock.recv(4096)
                        if not chunk:
                            break
                        request_data += chunk
                        if b"\r\n\r\n" in request_data:
                            break
                except:
                    pass
                
                if request_data:
                    req_text = request_data.decode('utf-8', errors='ignore')
                    lines = req_text.split('\r\n')
                    first_line = lines[0] if lines else ""
                    parts = first_line.split(' ')
                    method = parts[0] if parts else "GET"
                    url = parts[1] if len(parts) > 1 else "/"
                    
                    # Route based on URL
                    if "/settings/application/" in url or "/settings-compressed/application/" in url:
                        self._serve_settings_response(ssl_sock, json_body, url, method, hostname)
                    elif "gamejoin" in url.lower():
                        self._forward_and_log_gamejoin(ssl_sock, hostname, orig_addr, orig_port, url, method, request_data)
                    else:
                        self.passthrough_count += 1
                        # Trigger cacert protection when /client-version/ is seen
                        if "/client-version/" in url and self.on_client_version_callback:
                            try:
                                self.on_client_version_callback()
                            except:
                                pass
                        self._tunnel_ssl_to_original(ssl_sock, hostname, orig_addr, orig_port, request_data)
                
                try:
                    ssl_sock.close()
                except:
                    pass
            finally:
                if cert_path:
                    try: os.unlink(cert_path)
                    except: pass
                if key_path:
                    try: os.unlink(key_path)
                    except: pass
        except Exception as e:
            pass
    
    def _serve_settings_response(self, ssl_sock, json_body, url, method, hostname, keep_alive=False):
        """Serve fiddler.json content as the settings response"""
        try:
            # Reload current JSON
            try:
                with open(self.json_path, 'r', encoding='utf-8') as f:
                    current_json = f.read()
            except:
                current_json = json_body if json_body else "{}"
            
            response_body = current_json.encode('utf-8')
            conn_header = b"Connection: keep-alive\r\nKeep-Alive: timeout=30, max=100\r\n" if keep_alive else b"Connection: close\r\n"
            response = (
                b"HTTP/1.1 200 OK\r\n"
                b"Content-Type: application/json\r\n"
                + f"Content-Length: {len(response_body)}\r\n".encode()
                + conn_header
                + b"\r\n"
                + response_body
            )
            ssl_sock.sendall(response)
            self.intercepted_count += 1
            self.add_log(f"[SETTINGS] {method} {hostname}{url}")
        except Exception as e:
            pass
    
    def _forward_and_log_gamejoin(self, ssl_client, hostname, orig_addr, orig_port, url, method, request_data):
        """Forward gamejoin request to real server and log it"""
        try:
            remote_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            remote_sock.settimeout(10.0)
            remote_sock.connect((orig_addr, int(orig_port)))
            
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            ctx.set_alpn_protocols(['http/1.1'])  # Force HTTP/1.1
            remote_ssl = ctx.wrap_socket(remote_sock, server_hostname=hostname)
            
            remote_ssl.sendall(request_data)
            
            response = b""
            remote_ssl.settimeout(5.0)
            while True:
                try:
                    chunk = remote_ssl.recv(8192)
                    if not chunk:
                        break
                    response += chunk
                except:
                    break
            
            # Extract status code for logging
            status = "???"
            try:
                first_line = response.split(b"\r\n")[0].decode('utf-8', errors='ignore')
                parts = first_line.split(" ")
                if len(parts) >= 2:
                    status = parts[1]
            except:
                pass
            
            self.add_log(f"[GAMEJOIN] {method} {hostname}{url} -> {status}")
            
            if response:
                ssl_client.sendall(response)
            
            remote_ssl.close()
            remote_sock.close()
        except Exception as e:
            self.add_log(f"[GAMEJOIN] {method} {hostname}{url} -> Error: {str(e)}")
    
    def _tunnel_ssl_to_original(self, ssl_client, hostname, orig_addr, orig_port, initial_request):
        """Tunnel decrypted traffic to real server (re-encrypt for server side)"""
        try:
            remote_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            remote_sock.settimeout(10.0)
            remote_sock.connect((orig_addr, int(orig_port)))
            
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            ctx.set_alpn_protocols(['http/1.1'])  # Force HTTP/1.1
            remote_ssl = ctx.wrap_socket(remote_sock, server_hostname=hostname)
            
            remote_ssl.sendall(initial_request)
            self._bidirectional_relay(ssl_client, remote_ssl)
            
            remote_ssl.close()
            remote_sock.close()
        except:
            pass
    
    def _tunnel_to_original(self, client_sock, dst_addr, dst_port):
        """Tunnel raw TCP traffic to original destination without TLS interception"""
        try:
            remote_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            remote_sock.settimeout(10.0)
            remote_sock.connect((dst_addr, int(dst_port)))
            self._bidirectional_relay(client_sock, remote_sock)
            remote_sock.close()
        except:
            pass
    
    def _bidirectional_relay(self, sock1, sock2):
        """Relay data bidirectionally between two sockets using select"""
        sockets = [sock1, sock2]
        timeout = 30.0
        while True:
            try:
                readable, _, errors = select.select(sockets, [], sockets, timeout)
            except:
                break
            if errors:
                break
            if not readable:
                break
            for s in readable:
                try:
                    data = s.recv(8192)
                    if not data:
                        return
                    other = sock2 if s is sock1 else sock1
                    other.sendall(data)
                except:
                    return
    
    def _recv_line(self, sock):
        """Receive a line from a socket using buffered I/O"""
        try:
            # Use makefile for buffered reads instead of byte-by-byte recv(1)
            if not hasattr(sock, '_makefile_cache'):
                sock._makefile_cache = sock.makefile('rb')
            line = sock._makefile_cache.readline()
            if not line:
                return ""
            return line.decode('utf-8', errors='ignore')
        except:
            return ""
    
    def _handle_connect_legacy(self, client_sock, hostname, port, json_body):
        """Legacy CONNECT handler for backwards compatibility"""
        try:
            is_roblox = "clientsettingscdn.roblox.com" in hostname
            if is_roblox and self.ca_cert_path and self.ca_key_path and os.path.exists(self.ca_cert_path) and os.path.exists(self.ca_key_path):
                client_sock.send(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                cert_pem, key_pem = self._generate_leaf_cert(hostname)
                if cert_pem and key_pem:
                    import tempfile
                    cert_path = None
                    key_path = None
                    try:
                        with tempfile.NamedTemporaryFile(delete=False, suffix='.pem', mode='wb') as f:
                            f.write(cert_pem if isinstance(cert_pem, bytes) else cert_pem.encode())
                            cert_path = f.name
                        with tempfile.NamedTemporaryFile(delete=False, suffix='.pem', mode='wb') as f:
                            f.write(key_pem if isinstance(key_pem, bytes) else key_pem.encode())
                            key_path = f.name
                        ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                        ssl_context.set_alpn_protocols(['http/1.1'])  # Force HTTP/1.1
                        ssl_context.load_cert_chain(certfile=cert_path, keyfile=key_path)
                        ssl_sock = ssl_context.wrap_socket(client_sock, server_side=True)
                        self._process_ssl_request(ssl_sock, hostname, json_body)
                        try: ssl_sock.close()
                        except: pass
                    finally:
                        if cert_path:
                            try: os.unlink(cert_path)
                            except: pass
                        if key_path:
                            try: os.unlink(key_path)
                            except: pass
            else:
                client_sock.send(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                self._tunnel_connection(client_sock, hostname, port)
        except Exception as e:
            pass
    
    def _handle_http(self, client_sock, method, target, json_body):
        """Handle regular HTTP request - intercept Roblox settings URLs"""
        try:
            if "clientsettingscdn.roblox.com" in target and ("/settings/application/" in target or "/settings-compressed/application/" in target):
                try:
                    with open(self.json_path, 'r', encoding='utf-8') as f:
                        current_json = f.read()
                except:
                    current_json = "{}"
                
                response = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(current_json)}\r\n"
                    "Connection: close\r\n"
                    "\r\n"
                    f"{current_json}"
                )
                client_sock.send(response.encode('utf-8'))
                self.intercepted_count += 1
                self.add_log(f"[SETTINGS] {method} {target}")
            else:
                self.passthrough_count += 1
        except Exception as e:
            pass
    
    def _forward_ssl_request(self, ssl_sock, request_data, hostname):
        """Forward request to real server and relay response"""
        try:
            real_ctx = ssl.create_default_context()
            real_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            real_sock.settimeout(10)
            real_sock.connect((hostname, 443))
            real_ssl = real_ctx.wrap_socket(real_sock, server_hostname=hostname)
            real_ssl.send(request_data)
            response = b""
            real_ssl.settimeout(3.0)
            while True:
                try:
                    chunk = real_ssl.recv(8192)
                    if not chunk:
                        break
                    response += chunk
                except:
                    break
            if response:
                ssl_sock.send(response)
            real_ssl.close()
            real_sock.close()
        except Exception as e:
            try:
                ssl_sock.send(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except:
                pass
    
    def _tunnel_connection(self, client_sock, hostname, port):
        """Tunnel a connection between client and upstream server"""
        try:
            upstream_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            upstream_sock.settimeout(10)
            upstream_sock.connect((hostname, port))
            self._bidirectional_relay(client_sock, upstream_sock)
            upstream_sock.close()
        except Exception as e:
            pass
        finally:
            try:
                upstream_sock.close()
            except:
                pass

    def _process_ssl_request(self, ssl_sock, hostname, json_body):
        """Process an SSL request and intercept if it matches Roblox settings"""
        try:
            inner_req = b""
            ssl_sock.settimeout(2.0)
            while True:
                try:
                    chunk = ssl_sock.recv(4096)
                    if not chunk:
                        break
                    inner_req += chunk
                    if b"\r\n\r\n" in inner_req:
                        break
                except socket.timeout:
                    break
            
            if not inner_req:
                return
            
            req_text = inner_req.decode('utf-8', errors='ignore')
            request_lines = req_text.split('\r\n')
            if not request_lines:
                return
            
            request_line = request_lines[0]
            parts = request_line.split(' ')
            method = parts[0] if len(parts) > 0 else ""
            url = parts[1] if len(parts) > 1 else ""
            
            is_settings = "/settings/application/" in url or "/settings-compressed/application/" in url
            
            if is_settings:
                try:
                    with open(self.json_path, 'r', encoding='utf-8') as f:
                        json_body = f.read()
                except:
                    pass
                
                if json_body:
                    response = (
                        "HTTP/1.1 200 OK\r\n"
                        "Content-Type: application/json\r\n"
                        f"Content-Length: {len(json_body)}\r\n"
                        "Connection: close\r\n"
                        "\r\n"
                        f"{json_body}"
                    )
                    ssl_sock.send(response.encode('utf-8'))
                    self.intercepted_count += 1
                    self.add_log(f"[SETTINGS] {method} {hostname}{url}")
            else:
                self._forward_ssl_request(ssl_sock, inner_req, hostname)
                self.passthrough_count += 1
        except Exception as e:
            print(f"Error processing SSL request: {e}")
