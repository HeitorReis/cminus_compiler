"""Text-only USB terminal. No scheduler, filesystem or target I/O provider."""

import argparse
import sys
import threading


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', required=True, help='UNO USB serial port')
    args = parser.parse_args()
    try:
        import serial
    except ImportError:
        parser.exit(1, 'Install pyserial to use the USB terminal.\n')
    stopped = threading.Event()
    try:
        with serial.Serial(args.port, 115200, timeout=0.1, write_timeout=1) as port:
            def display():
                try:
                    while not stopped.is_set():
                        data = port.read(port.in_waiting or 1)
                        if data:
                            sys.stdout.write(data.decode('ascii', errors='replace'))
                            sys.stdout.flush()
                except (OSError, serial.SerialException) as error:
                    print(f'\nSerial disconnected: {error}', file=sys.stderr)
                    stopped.set()

            reader = threading.Thread(target=display, daemon=True)
            reader.start()
            try:
                for line in sys.stdin:
                    if stopped.is_set():
                        break
                    port.write(line.encode('ascii'))
            except KeyboardInterrupt:
                pass
            finally:
                stopped.set()
                reader.join(timeout=1)
    except (OSError, serial.SerialException, UnicodeError) as error:
        parser.exit(1, f'Terminal error: {error}\n')


if __name__ == '__main__':
    main()
