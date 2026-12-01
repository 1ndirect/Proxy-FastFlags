import ctypes

from diversion.app import FlagBrowserOverlay


def main():
    try:
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.kernel32.SetPriorityClass(handle, 0x00008000)
    except:
        pass
    app = FlagBrowserOverlay()
    app.run()


if __name__ == "__main__":
    main()
