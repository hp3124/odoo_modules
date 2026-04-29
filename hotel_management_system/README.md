# Hotel Management Dashboard for Odoo

A custom Odoo module to manage hotels, rooms, guests, and bookings, with a modern OWL dashboard and analytics charts.

## Features

- Hotel, Room, Guest, and Booking management (CRUD)
- Booking workflow: Draft, Confirmed, Checked In, Checked Out, Cancelled
- Auto room assignment and booking conflict detection
- Quick check-in and check-out actions
- Discuss integration (chatter, followers, activities)
- OWL dashboard with KPI cards and interactive charts

## Requirements

- Odoo 17 Community or Enterprise
- Python environment compatible with your Odoo installation
- Access to Odoo addons path configuration

## Module Location

Current module folder:

- C:/Users/ADMIN/OneDrive/Desktop/Odoo/hotel_management_dashboard

## How to Run (Windows)

### 1. Add module path to Odoo addons_path

Open your Odoo config file (example: odoo.conf) and ensure addons_path includes your custom addons root.

Example:

addons_path = C:/Program Files/Odoo 17/server/odoo/addons,C:/Users/ADMIN/OneDrive/Desktop/Odoo

Important:

- Include the parent folder of the module (Desktop/Odoo), not only the module folder itself.

### 2. Restart Odoo service/server

If using Odoo as a Windows service, restart it from Services.
If running manually, stop and start Odoo again.

### 3. Update app list

In Odoo UI:

- Go to Apps
- Enable Developer Mode
- Click Update Apps List

### 4. Install the module

In Odoo Apps, search for:

- Hotel Management Dashboard

Click Install.

## How to Run (Command Line Alternative)

If you run Odoo from terminal, you can update/install via command:

odoo-bin -c "C:/path/to/odoo.conf" -d your_database -u hotel_management_dashboard

Then start/restart your Odoo server normally.

## One-Command Upgrade Script (Windows)

This module includes:

- upgrade_module.bat

Run from the module folder:

upgrade_module.bat "C:/Program Files/Odoo 17/server/odoo-bin" "C:/Program Files/Odoo 17/server/odoo.conf" your_database

Optional: restart Windows Odoo service after upgrade:

upgrade_module.bat "C:/Program Files/Odoo 17/server/odoo-bin" "C:/Program Files/Odoo 17/server/odoo.conf" your_database "odoo-server-17"

Notes:

- Use your real service name (check in Windows Services).
- If Odoo runs manually (not as a service), do not pass the service name.
- The script uses --stop-after-init for safe module update runs.

## First-Time Usage

1. Open Hotel Management menu.
2. Create at least one Hotel.
3. Create Rooms under that Hotel.
4. Create Guests.
5. Create Bookings and confirm them.
6. Open Dashboard to view KPIs and charts.

## Discuss Integration

Each booking has chatter enabled:

- Log internal notes
- Track messages
- Schedule activities for staff

This supports internal team communication linked to booking records.

## Troubleshooting

### Module not visible in Apps

- Confirm addons_path includes C:/Users/ADMIN/OneDrive/Desktop/Odoo
- Confirm module folder name is exactly hotel_management_dashboard
- Restart Odoo and Update Apps List again

### Assets or dashboard not loading

- Upgrade module:
  - Apps -> search module -> Upgrade
- Clear browser cache and hard refresh
- Ensure web dependency is installed (already declared in manifest)

### Access errors

- Log in with an internal user
- Confirm user has rights to open custom app menus

## Technical Notes

- Backend: Python ORM models in models/
- Views and menus: XML files in views/
- Security: security/ir.model.access.csv
- Sequence data: data/hotel_booking_sequence.xml
- Frontend dashboard: OWL + Chart.js assets in static/src/

## Next Improvements (Optional)

- Add housekeeping task board
- Add maintenance request workflow and alerts
- Add scheduled daily occupancy email summaries
- Add role-specific groups (Manager, Front Desk, Housekeeping)
