from odoo import fields, models


class HotelHousekeeping(models.Model):
    _name = "hotel.housekeeping"
    _description = "Hotel Housekeeping"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "scheduled_date desc, priority desc"

    name = fields.Char(required=True, tracking=True)
    room_id = fields.Many2one("hotel.room", required=True, ondelete="cascade", index=True, tracking=True)
    hotel_id = fields.Many2one(related="room_id.hotel_id", store=True, readonly=True)
    booking_id = fields.Many2one("hotel.booking", index=True)
    assigned_to = fields.Many2one("res.users", string="Assigned To", tracking=True)
    task_type = fields.Selection(
        [
            ("cleaning", "Cleaning"),
            ("inspection", "Inspection"),
            ("turndown", "Turndown"),
            ("deep_cleaning", "Deep Cleaning"),
        ],
        default="cleaning",
        required=True,
    )
    scheduled_date = fields.Datetime(required=True, tracking=True)
    priority = fields.Selection(
        [("0", "Low"), ("1", "Normal"), ("2", "High")],
        default="1",
        required=True,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("assigned", "Assigned"),
            ("done", "Done"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        tracking=True,
    )
    note = fields.Text()

    def action_assign(self):
        self.write({"state": "assigned"})

    def action_done(self):
        self.write({"state": "done"})
        for rec in self.filtered(lambda r: r.task_type in ("cleaning", "deep_cleaning")):
            rec.room_id.status = "available"

    def action_cancel(self):
        self.write({"state": "cancelled"})
