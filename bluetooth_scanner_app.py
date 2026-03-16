#!/usr/bin/env python3
"""
Bluetooth Scanner - Desktop Application
Discovers BLE devices using Windows Bluetooth adapter
"""

import tkinter as tk
from tkinter import ttk, messagebox
import asyncio
import threading
import time
import platform
from dataclasses import dataclass, field
from typing import Callable

DEFAULT_SCAN_DURATION = 15
DEFAULT_RSSI_FALLBACK = -85
RSSI_GOOD_THRESHOLD = -60
RSSI_FAIR_THRESHOLD = -75


@dataclass
class DeviceInfo:
    address: str
    name: str
    rssi: int
    timestamp: str
    device_type: str


class BluetoothScanner:
    def __init__(self, gui_callback: Callable):
        self._devices: list[DeviceInfo] = []
        self._scanning = False
        self._lock = threading.Lock()
        self._gui_callback = gui_callback

    @property
    def devices(self) -> list[DeviceInfo]:
        with self._lock:
            return list(self._devices)

    @property
    def scanning(self) -> bool:
        return self._scanning

    def _device_discovered(self, device, advertisement_data) -> None:
        rssi = getattr(advertisement_data, 'rssi', DEFAULT_RSSI_FALLBACK)
        device_info = DeviceInfo(
            address=device.address,
            name=device.name or "Unknown BLE Device",
            rssi=rssi,
            timestamp=time.strftime("%H:%M:%S"),
            device_type="BLE Device"
        )

        with self._lock:
            existing = next((d for d in self._devices if d.address == device.address), None)
            if existing:
                existing.rssi = rssi
                existing.timestamp = device_info.timestamp
                self._gui_callback("device_updated", existing)
            else:
                self._devices.append(device_info)
                self._gui_callback("device_found", device_info)

    async def _scan_windows(self, duration: int) -> None:
        try:
            from bleak import BleakScanner
            scanner = BleakScanner(detection_callback=self._device_discovered)
            await scanner.start()

            start_time = time.time()
            while time.time() - start_time < duration and self._scanning:
                await asyncio.sleep(0.1)

            await scanner.stop()
        except Exception as e:
            self._gui_callback("error", str(e))

    async def perform_scan(self, duration: int = DEFAULT_SCAN_DURATION) -> None:
        self._scanning = True
        with self._lock:
            self._devices.clear()

        if platform.system() == "Windows":
            await self._scan_windows(duration)
        else:
            self._gui_callback("error", "Non-Windows platforms not fully supported")

        self._scanning = False

    def stop(self) -> None:
        self._scanning = False


class BluetoothScannerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Bluetooth Scanner")
        self.root.geometry("900x700")
        self.root.resizable(True, True)

        self._scanner = BluetoothScanner(self._gui_callback)
        self._scan_thread: threading.Thread | None = None
        self._scan_start_time = 0.0

        self._setup_ui()
        self._update_status("Ready to scan. Enable Bluetooth in Windows Settings.")

    def _setup_ui(self) -> None:
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(3, weight=1)

        ttk.Label(main_frame, text="Bluetooth Scanner", font=("Arial", 16, "bold")).grid(
            row=0, column=0, columnspan=3, pady=(0, 10)
        )

        info_text = f"Platform: {platform.system()}"
        ttk.Label(main_frame, text=info_text, foreground="blue").grid(
            row=1, column=0, columnspan=3, pady=(0, 10)
        )

        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=3, pady=(0, 10))

        self._scan_button = ttk.Button(button_frame, text="Start Scan", command=self._start_scan)
        self._scan_button.grid(row=0, column=0, padx=(0, 5))

        self._stop_button = ttk.Button(button_frame, text="Stop Scan", command=self._stop_scan, state="disabled")
        self._stop_button.grid(row=0, column=1, padx=(0, 5))

        self._clear_button = ttk.Button(button_frame, text="Clear All", command=self._clear_devices)
        self._clear_button.grid(row=0, column=2, padx=(0, 5))

        stats_frame = ttk.LabelFrame(main_frame, text="Statistics", padding="5")
        stats_frame.grid(row=3, column=0, columnspan=3, pady=(0, 10), sticky=(tk.W, tk.E))

        self._device_count_label = ttk.Label(stats_frame, text="Devices: 0")
        self._device_count_label.grid(row=0, column=0, padx=(0, 10))

        self._scan_time_label = ttk.Label(stats_frame, text="Scan Time: 0s")
        self._scan_time_label.grid(row=0, column=1, padx=(0, 10))

        self._avg_rssi_label = ttk.Label(stats_frame, text="Avg RSSI: -- dBm")
        self._avg_rssi_label.grid(row=0, column=2, padx=(0, 10))

        self._status_label = ttk.Label(main_frame, text="", foreground="blue")
        self._status_label.grid(row=4, column=0, columnspan=3, pady=(0, 10))

        devices_frame = ttk.LabelFrame(main_frame, text="Discovered Devices", padding="5")
        devices_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S))

        columns = ("#", "Name", "Address", "RSSI", "Signal", "Type", "Time")
        self._tree = ttk.Treeview(devices_frame, columns=columns, show="headings", height=15)

        for col in columns:
            self._tree.heading(col, text=col.replace("#", "Number"))

        self._tree.column("#", width=40, anchor="center")
        self._tree.column("Name", width=200)
        self._tree.column("Address", width=150)
        self._tree.column("RSSI", width=80, anchor="center")
        self._tree.column("Signal", width=80, anchor="center")
        self._tree.column("Type", width=100)
        self._tree.column("Time", width=80, anchor="center")

        scrollbar = ttk.Scrollbar(devices_frame, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=scrollbar.set)

        self._tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))

        devices_frame.columnconfigure(0, weight=1)
        devices_frame.rowconfigure(0, weight=1)

        self._tree.bind("<Double-1>", self._show_device_details)

    def _gui_callback(self, event_type: str, data: DeviceInfo | str) -> None:
        if event_type == "device_found":
            self.root.after(0, lambda: self._add_device(data))
        elif event_type == "device_updated":
            self.root.after(0, lambda: self._update_device(data))
        elif event_type == "error":
            self.root.after(0, lambda: self._show_error(str(data)))

    def _add_device(self, device: DeviceInfo | str) -> None:
        if isinstance(device, str):
            return
        self._tree.insert("", 0, values=(
            len(self._scanner.devices),
            device.name,
            device.address,
            f"{device.rssi} dBm",
            self._signal_quality(device.rssi),
            device.device_type,
            device.timestamp,
        ))
        self._update_statistics()

    def _update_device(self, device: DeviceInfo | str) -> None:
        if isinstance(device, str):
            return
        for item in self._tree.get_children():
            if self._tree.item(item, "values")[2] == device.address:
                self._tree.item(item, values=(
                    self._tree.item(item, "values")[0],
                    device.name,
                    device.address,
                    f"{device.rssi} dBm",
                    self._signal_quality(device.rssi),
                    device.device_type,
                    device.timestamp,
                ))
                break
        self._update_statistics()

    def _signal_quality(self, rssi: int) -> str:
        if rssi >= RSSI_GOOD_THRESHOLD:
            return "Good"
        elif rssi >= RSSI_FAIR_THRESHOLD:
            return "Fair"
        return "Poor"

    def _update_statistics(self) -> None:
        devices = self._scanner.devices
        self._device_count_label.config(text=f"Devices: {len(devices)}")

        if self._scan_start_time > 0:
            elapsed = int(time.time() - self._scan_start_time)
            self._scan_time_label.config(text=f"Scan Time: {elapsed}s")

        if devices:
            avg_rssi = sum(d.rssi for d in devices) / len(devices)
            self._avg_rssi_label.config(text=f"Avg RSSI: {avg_rssi:.1f} dBm")
        else:
            self._avg_rssi_label.config(text="Avg RSSI: -- dBm")

    def _update_status(self, message: str) -> None:
        self._status_label.config(text=message)

    def _show_error(self, error_msg: str) -> None:
        self._update_status(f"Error: {error_msg}")
        messagebox.showerror("Bluetooth Scanner Error", error_msg)

    def _start_scan(self) -> None:
        if not self._check_bluetooth():
            return

        self._scan_button.config(state="disabled")
        self._stop_button.config(state="normal")
        self._clear_button.config(state="disabled")

        self._scan_start_time = time.time()
        self._update_status("Scanning for Bluetooth devices...")
        self._update_statistics()

        def scan_worker() -> None:
            asyncio.run(self._scanner.perform_scan())
            self.root.after(0, self._on_scan_complete)

        self._scan_thread = threading.Thread(target=scan_worker, daemon=True)
        self._scan_thread.start()

    def _stop_scan(self) -> None:
        if self._scanner.scanning:
            self._scanner.stop()
            self._update_status("Stopping scan...")

    def _on_scan_complete(self) -> None:
        self._scan_button.config(state="normal")
        self._stop_button.config(state="disabled")
        self._clear_button.config(state="normal")

        devices = self._scanner.devices
        scan_time = int(time.time() - self._scan_start_time)

        if devices:
            self._update_status(f"Scan completed! Found {len(devices)} devices in {scan_time} seconds.")
        else:
            self._update_status(f"Scan completed in {scan_time} seconds. No devices found.")

        self._update_statistics()

    def _clear_devices(self) -> None:
        for item in self._tree.get_children():
            self._tree.delete(item)
        self._update_statistics()
        self._update_status("Device list cleared.")

    def _show_device_details(self, event) -> None:
        selection = self._tree.selection()
        if not selection:
            return

        values = self._tree.item(selection[0], "values")
        details = f"""Device Details:

Name: {values[1]}
Address: {values[2]}
RSSI: {values[3]}
Signal Quality: {values[4]}
Type: {values[5]}
Discovery Time: {values[6]}"""

        messagebox.showinfo("Device Details", details)

    def _check_bluetooth(self) -> bool:
        try:
            from bleak import BleakScanner
            return True
        except ImportError:
            messagebox.showerror(
                "Bluetooth Not Available",
                "Bleak library not installed.\nRun: pip install bleak"
            )
            return False


def main() -> None:
    try:
        from bleak import BleakScanner
    except ImportError:
        print("Warning: Bleak not installed. Run: pip install bleak")

    root = tk.Tk()
    app = BluetoothScannerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()