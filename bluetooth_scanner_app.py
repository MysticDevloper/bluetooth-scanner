#!/usr/bin/env python3
"""
Real Bluetooth Scanner - Desktop Application
Windows executable that discovers real Bluetooth devices
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import asyncio
import threading
import time
import sys
import platform

# Check if running on Windows and try to use Bleak for BLE scanning
if platform.system() == "Windows":
    try:
        import bleak
        from bleak import BleakScanner

        BLUETOOTH_AVAILABLE = True
        SCAN_MODE = "BLE (Windows)"
    except ImportError:
        BLUETOOTH_AVAILABLE = False
        SCAN_MODE = "None"
else:
    try:
        import bluetooth

        BLUETOOTH_AVAILABLE = True
        SCAN_MODE = "Classic (Linux/Mac)"
    except ImportError:
        BLUETOOTH_AVAILABLE = False
        SCAN_MODE = "None"


class RealBluetoothScanner:
    def __init__(self, gui_callback):
        self.devices_found = []
        self.scanning = False
        self.gui_callback = gui_callback  # Callback to update GUI

    def device_discovered_callback(self, device, advertisement_data):
        """Callback for when BLE devices are discovered"""
        device_info = {
            "address": device.address,
            "name": device.name or "Unknown BLE Device",
            "rssi": advertisement_data.rssi
            if hasattr(advertisement_data, "rssi")
            else -85,
            "timestamp": time.strftime("%H:%M:%S"),
            "type": "BLE Device",
        }

        # Check if device already exists
        existing = next(
            (d for d in self.devices_found if d["address"] == device.address), None
        )
        if not existing:
            self.devices_found.append(device_info)
            # Update GUI from main thread
            self.gui_callback("device_found", device_info)
        else:
            # Update existing device
            existing["rssi"] = device_info["rssi"]
            existing["timestamp"] = device_info["timestamp"]
            self.gui_callback("device_updated", existing)

    async def scan_real_devices_windows(self, duration=15):
        """Real BLE scanning using Windows Bluetooth adapter"""
        try:
            scanner = BleakScanner(detection_callback=self.device_discovered_callback)
            await scanner.start()

            start_time = time.time()
            while time.time() - start_time < duration and self.scanning:
                await asyncio.sleep(0.1)

            await scanner.stop()

        except Exception as e:
            self.gui_callback("error", f"BLE scan failed: {e}")

    def scan_classic_devices(self):
        """Classic Bluetooth scanning for Linux/Mac"""
        if not BLUETOOTH_AVAILABLE:
            self.gui_callback("error", "Bluetooth libraries not available")
            return

        try:
            import bluetooth

            devices = bluetooth.discover_devices(duration=8, lookup_names=True)

            for addr, name in devices:
                device_info = {
                    "address": addr,
                    "name": name or "Unknown Device",
                    "rssi": -60,  # Classic BT doesn't provide RSSI easily
                    "timestamp": time.strftime("%H:%M:%S"),
                    "type": "Classic BT Device",
                }

                existing = next(
                    (d for d in self.devices_found if d["address"] == addr), None
                )
                if not existing:
                    self.devices_found.append(device_info)
                    self.gui_callback("device_found", device_info)

        except Exception as e:
            self.gui_callback("error", f"Classic BT scan failed: {e}")

    async def perform_scan(self, duration=15):
        """Perform real device scanning"""
        self.scanning = True
        self.devices_found = []

        if platform.system() == "Windows":
            await self.scan_real_devices_windows(duration)
        else:
            # Run classic BT scan in thread
            bt_thread = threading.Thread(target=self.scan_classic_devices)
            bt_thread.start()
            bt_thread.join()

        self.scanning = False


class BluetoothScannerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Real Bluetooth Scanner")
        self.root.geometry("900x700")
        self.root.resizable(True, True)

        self.scanner = RealBluetoothScanner(self.gui_callback)
        self.scan_thread = None
        self.scan_start_time = 0

        self.setup_ui()
        self.update_status("Ready to scan. Make sure Bluetooth is enabled.")

    def setup_ui(self):
        """Setup the user interface"""
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(3, weight=1)

        # Title
        title_label = ttk.Label(
            main_frame, text="Real Bluetooth Scanner", font=("Arial", 16, "bold")
        )
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 10))

        # Info label
        info_text = f"Platform: {platform.system()} | Mode: {SCAN_MODE}"
        info_label = ttk.Label(main_frame, text=info_text, foreground="blue")
        info_label.grid(row=1, column=0, columnspan=3, pady=(0, 10))

        # Control buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=2, column=0, columnspan=3, pady=(0, 10))

        self.scan_button = ttk.Button(
            button_frame,
            text="Start Scan",
            command=self.start_scan,
            style="Accent.TButton",
        )
        self.scan_button.grid(row=0, column=0, padx=(0, 5))

        self.stop_button = ttk.Button(
            button_frame, text="Stop Scan", command=self.stop_scan, state="disabled"
        )
        self.stop_button.grid(row=0, column=1, padx=(0, 5))

        self.clear_button = ttk.Button(
            button_frame,
            text="Clear All",
            command=self.clear_devices,
            style="Danger.TButton",
        )
        self.clear_button.grid(row=0, column=2, padx=(0, 5))

        # Statistics frame
        stats_frame = ttk.LabelFrame(main_frame, text="Statistics", padding="5")
        stats_frame.grid(
            row=3, column=0, columnspan=3, pady=(0, 10), sticky=(tk.W, tk.E)
        )

        # Statistics labels
        self.device_count_label = ttk.Label(stats_frame, text="Devices: 0")
        self.device_count_label.grid(row=0, column=0, padx=(0, 10))

        self.scan_time_label = ttk.Label(stats_frame, text="Scan Time: 0s")
        self.scan_time_label.grid(row=0, column=1, padx=(0, 10))

        self.avg_rssi_label = ttk.Label(stats_frame, text="Avg RSSI: -- dBm")
        self.avg_rssi_label.grid(row=0, column=2, padx=(0, 10))

        # Status label
        self.status_label = ttk.Label(main_frame, text="", foreground="blue")
        self.status_label.grid(row=4, column=0, columnspan=3, pady=(0, 10))

        # Devices list
        devices_frame = ttk.LabelFrame(
            main_frame, text="Discovered Devices", padding="5"
        )
        devices_frame.grid(
            row=5, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S)
        )

        # Treeview for devices
        columns = ("#", "Name", "Address", "RSSI", "Signal", "Type", "Time")
        self.tree = ttk.Treeview(
            devices_frame, columns=columns, show="headings", height=15
        )

        # Define column headings
        self.tree.heading("#", text="#")
        self.tree.heading("Name", text="Device Name")
        self.tree.heading("Address", text="Address")
        self.tree.heading("RSSI", text="RSSI")
        self.tree.heading("Signal", text="Signal")
        self.tree.heading("Type", text="Type")
        self.tree.heading("Time", text="Time")

        # Define column widths
        self.tree.column("#", width=40, anchor="center")
        self.tree.column("Name", width=200)
        self.tree.column("Address", width=150)
        self.tree.column("RSSI", width=80, anchor="center")
        self.tree.column("Signal", width=80, anchor="center")
        self.tree.column("Type", width=100)
        self.tree.column("Time", width=80, anchor="center")

        # Add scrollbar
        scrollbar = ttk.Scrollbar(
            devices_frame, orient="vertical", command=self.tree.yview
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        # Pack treeview and scrollbar
        self.tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))

        # Configure grid weights for devices frame
        devices_frame.columnconfigure(0, weight=1)
        devices_frame.rowconfigure(0, weight=1)

        # Apply some styling
        style = ttk.Style()
        style.configure("Accent.TButton", foreground="white", background="#007bff")
        style.configure("Danger.TButton", foreground="white", background="#dc3545")

        # Bind double-click to show device details
        self.tree.bind("<Double-1>", self.show_device_details)

        # Initialize empty tree
        self.update_device_list()

    def gui_callback(self, event_type, data):
        """Callback from scanner to update GUI"""
        if event_type == "device_found":
            self.root.after(0, lambda: self.add_device_to_tree(data))
        elif event_type == "device_updated":
            self.root.after(0, lambda: self.update_device_in_tree(data))
        elif event_type == "error":
            self.root.after(0, lambda: self.show_error(data))

    def add_device_to_tree(self, device):
        """Add device to treeview"""
        signal_quality = self.get_signal_quality(device["rssi"])

        # Insert at beginning (newest first)
        item_id = self.tree.insert(
            "",
            0,
            values=(
                len(self.scanner.devices_found),
                device["name"],
                device["address"],
                f"{device['rssi']} dBm",
                signal_quality,
                device["type"],
                device["timestamp"],
            ),
        )

        # Update statistics
        self.update_statistics()

        # Highlight new item briefly
        self.tree.item(item_id, tags=("new",))
        self.tree.tag_configure("new", background="#e3f2fd")
        self.root.after(2000, lambda: self.tree.item(item_id, tags=()))

    def update_device_in_tree(self, device):
        """Update existing device in treeview"""
        for item in self.tree.get_children():
            values = self.tree.item(item, "values")
            if values[2] == device["address"]:  # Address column
                signal_quality = self.get_signal_quality(device["rssi"])
                self.tree.item(
                    item,
                    values=(
                        values[0],  # Keep number
                        device["name"],
                        device["address"],
                        f"{device['rssi']} dBm",
                        signal_quality,
                        device["type"],
                        device["timestamp"],
                    ),
                )
                break

        self.update_statistics()

    def get_signal_quality(self, rssi):
        """Get signal quality label"""
        if rssi >= -60:
            return "Good"
        elif rssi >= -75:
            return "Fair"
        else:
            return "Poor"

    def update_statistics(self):
        """Update statistics display"""
        device_count = len(self.scanner.devices_found)
        self.device_count_label.config(text=f"Devices: {device_count}")

        if self.scan_start_time > 0:
            elapsed = int(time.time() - self.scan_start_time)
            self.scan_time_label.config(text=f"Scan Time: {elapsed}s")

        # Calculate average RSSI
        if self.scanner.devices_found:
            avg_rssi = sum(d["rssi"] for d in self.scanner.devices_found) / len(
                self.scanner.devices_found
            )
            self.avg_rssi_label.config(text=f"Avg RSSI: {avg_rssi:.1f} dBm")
        else:
            self.avg_rssi_label.config(text="Avg RSSI: -- dBm")

    def update_status(self, message):
        """Update status message"""
        self.status_label.config(text=message)

    def show_error(self, error_msg):
        """Show error message"""
        self.update_status(f"Error: {error_msg}")
        messagebox.showerror("Bluetooth Scanner Error", error_msg)

    def start_scan(self):
        """Start scanning for devices"""
        if not BLUETOOTH_AVAILABLE:
            messagebox.showerror(
                "Bluetooth Not Available",
                "Bluetooth libraries not installed.\nRun: pip install bleak",
            )
            return

        self.scan_button.config(state="disabled")
        self.stop_button.config(state="normal")
        self.clear_button.config(state="disabled")

        self.scan_start_time = time.time()
        self.update_status("Scanning for Bluetooth devices...")
        self.update_statistics()

        # Start scan in background thread
        def scan_worker():
            asyncio.run(self.scanner.perform_scan())

            # Update UI when scan completes
            self.root.after(0, self.on_scan_complete)

        self.scan_thread = threading.Thread(target=scan_worker, daemon=True)
        self.scan_thread.start()

    def stop_scan(self):
        """Stop scanning"""
        if self.scanner.scanning:
            self.scanner.scanning = False
            self.update_status("Stopping scan...")

    def on_scan_complete(self):
        """Called when scan completes"""
        self.scan_button.config(state="normal")
        self.stop_button.config(state="disabled")
        self.clear_button.config(state="normal")

        device_count = len(self.scanner.devices_found)
        scan_time = int(time.time() - self.scan_start_time)

        if device_count > 0:
            self.update_status(
                f"Scan completed! Found {device_count} devices in {scan_time} seconds."
            )
        else:
            self.update_status(
                f"Scan completed in {scan_time} seconds. No devices found."
            )

        self.update_statistics()

    def clear_devices(self):
        """Clear all devices"""
        self.scanner.devices_found = []
        self.update_device_list()
        self.update_statistics()
        self.update_status("Device list cleared.")

    def update_device_list(self):
        """Update the device list display"""
        # Clear existing items
        for item in self.tree.get_children():
            self.tree.delete(item)

        # Add all devices
        for i, device in enumerate(self.scanner.devices_found, 1):
            signal_quality = self.get_signal_quality(device["rssi"])
            self.tree.insert(
                "",
                "end",
                values=(
                    i,
                    device["name"],
                    device["address"],
                    f"{device['rssi']} dBm",
                    signal_quality,
                    device["type"],
                    device["timestamp"],
                ),
            )

        self.update_statistics()

    def show_device_details(self, event):
        """Show detailed information about selected device"""
        selection = self.tree.selection()
        if not selection:
            return

        item = self.tree.item(selection[0])
        values = item["values"]

        details = f"""Device Details:

Name: {values[1]}
Address: {values[2]}
RSSI: {values[3]}
Signal Quality: {values[4]}
Type: {values[5]}
Discovery Time: {values[6]}

This device was discovered during the last scan."""

        messagebox.showinfo("Device Details", details)


def main():
    if not BLUETOOTH_AVAILABLE:
        print("Warning: Bluetooth libraries not available.")
        print("For Windows: pip install bleak")
        print("For Linux: pip install pybluez")
        print("Application will still run but scanning won't work.")

    root = tk.Tk()
    app = BluetoothScannerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
