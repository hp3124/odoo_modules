from odoo import fields, models


class HotelMaintenance(models.Model):
    _name = "hotel.maintenance"
    _description = "Hotel Maintenance"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "request_date desc, priority desc"

    name = fields.Char(required=True, tracking=True)
    room_id = fields.Many2one("hotel.room", required=True, ondelete="cascade", index=True, tracking=True)
    hotel_id = fields.Many2one(related="room_id.hotel_id", store=True, readonly=True)
    assigned_to = fields.Many2one("res.users", string="Assigned To", tracking=True)
    request_date = fields.Datetime(default=fields.Datetime.now, required=True, tracking=True)
    maintenance_type = fields.Selection(
        [
            ("electrical", "Electrical"),
            ("plumbing", "Plumbing"),
            ("furniture", "Furniture"),
            ("it", "IT"),
            ("other", "Other"),
        ],
        default="other",
        required=True,
    )
    priority = fields.Selection(
        [("0", "Low"), ("1", "Normal"), ("2", "High"), ("3", "Critical")],
        default="1",
        required=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("in_progress", "In Progress"),
            ("done", "Done"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        tracking=True,
    )
    estimated_cost = fields.Monetary(default=0.0)
    company_id = fields.Many2one(
        related="hotel_id.company_id", store=True, readonly=True
    )
    currency_id = fields.Many2one(
        related="hotel_id.currency_id", store=True, readonly=True
    )
    note = fields.Text()

    def action_start(self):
        self.write({"state": "in_progress"})
        self.mapped("room_id").write({"status": "maintenance"})

    def action_done(self):
        self.write({"state": "done"})
        self.mapped("room_id").write({"status": "available"})

    def action_cancel(self):
        self.write({"state": "cancelled"})
