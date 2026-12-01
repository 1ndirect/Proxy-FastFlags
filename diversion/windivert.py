"""Kernel-level packet capture (WinDivert) for process-based traffic interception."""

import time
import os
import threading
import ctypes.wintypes


try:
    import pydivert
    from pydivert import WinDivert
    PYDIVERT_AVAILABLE = True
except ImportError:
    PYDIVERT_AVAILABLE = False


class WinDivertInterceptor:
    """Kernel-level packet interceptor using WinDivert for process-based traffic capture"""
    
    def __init__(self, proxy_port=8443):
        self.proxy_port = proxy_port
        self.running = False
        self.filter_by_pid = True
        self.process_names = ["RobloxPlayerBeta.exe"]
        self.own_pid = os.getpid()
        self.connection_table = {}  # src_port → (orig_dst_addr, orig_dst_port)
        self.pid_map = {}  # (src_addr, src_port, dst_addr, dst_port) → process_name
        self.pid_cache = {}  # pid (int) → process_name (str)
        self._network_handle = None
        self._socket_thread = None
        self._network_thread = None
        self._lock = threading.Lock()
        self._cleanup_timer = None
        self._error_message = ""
    
    def start(self):
        """Start WinDivert interceptor"""
        if not PYDIVERT_AVAILABLE:
            return False, "pydivert is not installed. Run: pip install pydivert"
        if self.running:
            return False, "Interceptor already running"
        
        self._error_message = ""
        
        try:
            self.running = True
            self._socket_thread = threading.Thread(target=self._run_socket_monitor, daemon=True)
            self._network_thread = threading.Thread(target=self._run_network_interceptor, daemon=True)
            self._socket_thread.start()
            time.sleep(0.3)  # Let socket monitor start first to build PID map
            self._network_thread.start()
            self._start_cleanup_timer()
            return True, "Network Capture started"
        except Exception as e:
            self.running = False
            msg = f"WinDivert failed to start: {str(e)}. Make sure the app is running as Administrator and your antivirus is not blocking WinDivert."
            self._error_message = msg
            return False, msg
    
    def stop(self):
        """Stop WinDivert interceptor"""
        self.running = False
        if self._cleanup_timer:
            self._cleanup_timer.cancel()
            self._cleanup_timer = None
        # Close WinDivert network handle to unblock recv loop
        try:
            if self._network_handle:
                self._network_handle.close()
                self._network_handle = None
        except:
            pass
        with self._lock:
            self.connection_table.clear()
            self.pid_map.clear()
        return True, "Network Capture stopped"
    
    def get_original_dest(self, client_port):
        """Look up original destination for a redirected connection"""
        with self._lock:
            return self.connection_table.get(client_port)
    
    def _get_process_name(self, pid):
        """Get process name from PID with caching"""
        if pid in self.pid_cache:
            return self.pid_cache[pid]
        try:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(
                PROCESS_QUERY_LIMITED_INFORMATION, False, pid
            )
            if handle:
                buf = ctypes.create_unicode_buffer(260)
                size = ctypes.wintypes.DWORD(260)
                if ctypes.windll.kernel32.QueryFullProcessImageNameW(
                    handle, 0, buf, ctypes.byref(size)
                ):
                    name = os.path.basename(buf.value)
                    self.pid_cache[pid] = name
                    ctypes.windll.kernel32.CloseHandle(handle)
                    return name
                ctypes.windll.kernel32.CloseHandle(handle)
        except:
            pass
        self.pid_cache[pid] = ""
        return ""
    
    def _should_intercept(self, process_name):
        """Check if traffic from this process should be intercepted"""
        if not self.filter_by_pid:
            return True  # Capture all when PID filter disabled
        if not process_name:
            return False
        return process_name.lower() in [p.strip().lower() for p in self.process_names]
    
    @staticmethod
    def _addr_to_str(addr):
        """Convert WinDivert uint32[4] address to IP string"""
        import struct
        # IPv4 is stored in the first element only (mapped IPv4)
        raw = struct.pack(">I", addr[0])
        return f"{raw[0]}.{raw[1]}.{raw[2]}.{raw[3]}"
    
    def _lookup_pid_by_port(self, src_port):
        """Real-time PID lookup by source port using Windows TCP table"""
        try:
            import ctypes
            from ctypes import wintypes
            
            iphlpapi = ctypes.windll.iphlpapi
            TCP_TABLE_OWNER_PID_ALL = 5
            AF_INET = 2
            
            class ROW(ctypes.Structure):
                _fields_ = [
                    ("dwState", wintypes.DWORD),
                    ("dwLocalAddr", wintypes.DWORD),
                    ("dwLocalPort", wintypes.DWORD),
                    ("dwRemoteAddr", wintypes.DWORD),
                    ("dwRemotePort", wintypes.DWORD),
                    ("dwOwningPid", wintypes.DWORD),
                ]
            
            class TABLE(ctypes.Structure):
                _fields_ = [
                    ("dwNumEntries", wintypes.DWORD),
                    ("table", ROW * 1),
                ]
            
            size = wintypes.DWORD(0)
            iphlpapi.GetExtendedTcpTable(None, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0)
            buf = (ctypes.c_byte * size.value)()
            ret = iphlpapi.GetExtendedTcpTable(buf, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0)
            
            if ret == 0:
                table = ctypes.cast(buf, ctypes.POINTER(TABLE)).contents
                rows = ctypes.cast(ctypes.byref(table.table), ctypes.POINTER(ROW * table.dwNumEntries)).contents
                for row in rows:
                    local_port = ((row.dwLocalPort & 0xFF) << 8) | ((row.dwLocalPort >> 8) & 0xFF)
                    if local_port == src_port:
                        pid = row.dwOwningPid
                        if pid != self.own_pid:
                            return self._get_process_name(pid)
        except:
            pass
        return ""
    
    def _run_socket_monitor(self):
        """Monitor TCP connections to map connections to process IDs using Windows TCP table API"""
        try:
            # Use GetExtendedTcpTable (iphlpapi) for PID mapping
            # This replaces WinDivert SOCKET layer which requires WinDivert 2.0+
            import ctypes
            from ctypes import wintypes
            
            iphlpapi = ctypes.windll.iphlpapi
            
            # MIB_TCP_STATE constants
            TCP_TABLE_OWNER_PID_ALL = 5
            AF_INET = 2
            
            class MIB_TCPROW_OWNER_PID(ctypes.Structure):
                _fields_ = [
                    ("dwState", wintypes.DWORD),
                    ("dwLocalAddr", wintypes.DWORD),
                    ("dwLocalPort", wintypes.DWORD),
                    ("dwRemoteAddr", wintypes.DWORD),
                    ("dwRemotePort", wintypes.DWORD),
                    ("dwOwningPid", wintypes.DWORD),
                ]
            
            class MIB_TCPTABLE_OWNER_PID(ctypes.Structure):
                _fields_ = [
                    ("dwNumEntries", wintypes.DWORD),
                    ("table", MIB_TCPROW_OWNER_PID * 1),
                ]
            
            def _ip_int_to_str(ip_int):
                """Convert network-byte-order DWORD to IP string"""
                return f"{ip_int & 0xFF}.{(ip_int >> 8) & 0xFF}.{(ip_int >> 16) & 0xFF}.{(ip_int >> 24) & 0xFF}"
            
            def _port_int_to_host(port_int):
                """Convert network-byte-order port to host order"""
                return ((port_int & 0xFF) << 8) | ((port_int >> 8) & 0xFF)
            
            while self.running:
                try:
                    # Get required buffer size
                    size = wintypes.DWORD(0)
                    iphlpapi.GetExtendedTcpTable(None, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0)
                    
                    buf = (ctypes.c_byte * size.value)()
                    ret = iphlpapi.GetExtendedTcpTable(buf, ctypes.byref(size), False, AF_INET, TCP_TABLE_OWNER_PID_ALL, 0)
                    
                    if ret == 0:  # NO_ERROR
                        table = ctypes.cast(buf, ctypes.POINTER(MIB_TCPTABLE_OWNER_PID)).contents
                        num = table.dwNumEntries
                        
                        # Access rows via pointer arithmetic
                        row_array = ctypes.cast(
                            ctypes.byref(table.table),
                            ctypes.POINTER(MIB_TCPROW_OWNER_PID * num)
                        ).contents
                        
                        for row in row_array:
                            remote_port = _port_int_to_host(row.dwRemotePort)
                            if remote_port != 443:
                                continue
                            
                            pid = row.dwOwningPid
                            if pid == self.own_pid:
                                continue
                            
                            process_name = self._get_process_name(pid)
                            local_ip = _ip_int_to_str(row.dwLocalAddr)
                            local_port = _port_int_to_host(row.dwLocalPort)
                            remote_ip = _ip_int_to_str(row.dwRemoteAddr)
                            
                            key = (local_ip, local_port, remote_ip, remote_port)
                            with self._lock:
                                self.pid_map[key] = process_name
                    
                    time.sleep(0.5)  # Poll every 500ms
                except Exception:
                    if not self.running:
                        break
                    time.sleep(1.0)
        except Exception as e:
            if self.running:
                self._error_message = f"Socket monitor error: {e}"
                print(f"Socket monitor error: {e}")
    
    def _run_network_interceptor(self):
        """Intercept network packets and redirect matching traffic to local proxy"""
        try:
            # Capture outbound to port 443 AND inbound from our proxy port
            # We need both directions for proper NAT: redirect outbound, restore inbound
            self._network_handle = WinDivert(
                "(outbound and tcp.DstPort == 443 and !loopback) or "
                f"(inbound and tcp.SrcPort == {self.proxy_port} and ip.SrcAddr == 127.0.0.1)"
            )
            self._network_handle.open()
            print("[WinDivert] Network interceptor opened successfully")
            while self.running:
                try:
                    packet = self._network_handle.recv()
                    if not packet:
                        continue
                    
                    if packet.is_outbound:
                        # OUTBOUND: redirect Roblox traffic to our proxy
                        key = (packet.src_addr, packet.src_port,
                               packet.dst_addr, packet.dst_port)
                        with self._lock:
                            process_name = self.pid_map.get(key, "")
                        
                        # Fallback: if PID map miss, try direct lookup by source port
                        if not process_name:
                            process_name = self._lookup_pid_by_port(packet.src_port)
                            if process_name:
                                with self._lock:
                                    self.pid_map[key] = process_name
                        
                        if self._should_intercept(process_name):
                            print(f"[WinDivert] REDIRECT {process_name}: {packet.src_addr}:{packet.src_port} -> {packet.dst_addr}:{packet.dst_port} => 127.0.0.1:{self.proxy_port}")
                            # Save original destination before redirecting
                            with self._lock:
                                self.connection_table[packet.src_port] = (
                                    packet.dst_addr, packet.dst_port
                                )
                            # Redirect to local proxy
                            packet.dst_addr = "127.0.0.1"
                            packet.dst_port = self.proxy_port
                    else:
                        # INBOUND: response from our proxy - restore original source
                        with self._lock:
                            orig = self.connection_table.get(packet.dst_port)
                        if orig:
                            orig_addr, orig_port = orig
                            print(f"[WinDivert] RESTORE inbound: 127.0.0.1:{self.proxy_port} => {orig_addr}:{orig_port}")
                            packet.src_addr = orig_addr
                            packet.src_port = orig_port
                    
                    # Re-inject packet (modified or not)
                    self._network_handle.send(packet)
                except Exception as exc:
                    if not self.running:
                        break
                    print(f"[WinDivert] Packet error: {exc}")
        except Exception as e:
            if self.running:
                self._error_message = f"Network interceptor error: {e}"
                print(f"Network interceptor error: {e}")
    
    def _start_cleanup_timer(self):
        """Periodically clean stale entries from connection table and PID cache"""
        if not self.running:
            return
        with self._lock:
            # Cap connection table at 1000 entries
            if len(self.connection_table) > 1000:
                keys = list(self.connection_table.keys())
                for k in keys[:500]:
                    del self.connection_table[k]
            # Cap PID map at 5000 entries
            if len(self.pid_map) > 5000:
                self.pid_map.clear()
                self.pid_cache.clear()
        self._cleanup_timer = threading.Timer(60.0, self._start_cleanup_timer)
        self._cleanup_timer.daemon = True
        self._cleanup_timer.start()
