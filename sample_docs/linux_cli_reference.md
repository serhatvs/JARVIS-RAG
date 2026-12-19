# Linux CLI Technical Reference (Public Documentation Notes)

Source attribution: Summarized from public Linux manual pages (https://man7.org/linux/man-pages/).

Checking service status: Use `systemctl status <service>` to inspect whether a Linux systemd background service is active, view its main PID, and read recent status lines.

Inspecting service logs: Use `journalctl -u <service> -n 50` to view the latest 50 log entries recorded by the systemd journal for a specific background unit.

Recursive text search: Use `grep -rn "pattern" <directory>` to search recursively through files while displaying matching line numbers.

File permissions: Use `chmod 600 <file>` to restrict file read and write access to the owner only, protecting local configuration files.
