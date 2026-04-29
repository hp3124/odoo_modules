from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HotelGuest(models.Model):
    _name = "hotel.guest"
    _description = "Guest"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"

    name = fields.Char(required=True, tracking=True)
    phone = fields.Char(tracking=True)
    email = fields.Char(tracking=True)

    id_type = fields.Selection([
        ("aadhaar", "Aadhaar"),
        ("passport", "Passport"),
        ("driving_license", "Driving Licence"),
        ("voter_id", "Voter ID"),
        ("national_id", "National ID"),
    ], string="ID Type", tracking=True)
    id_document = fields.Binary(string="ID Document", attachment=True)
    id_document_name = fields.Char(string="Document Name")

    address = fields.Text()
    notes = fields.Text()
    active = fields.Boolean(default=True)

    booking_ids = fields.One2many("hotel.booking", "guest_id")
    booking_count = fields.Integer(compute="_compute_booking_count")

    @api.depends("booking_ids")
    def _compute_booking_count(self):
        for rec in self:
            rec.booking_count = len(rec.booking_ids)

    @api.constrains("email")
    def _check_email(self):
        for rec in self:
            if rec.email and "@" not in rec.email:
                raise ValidationError(_("Invalid email format."))

    def action_view_bookings(self):
        self.ensure_one()
        bookings = self.booking_ids.sorted(key=lambda booking: (booking.check_in or fields.Datetime.now(), booking.id), reverse=True)
        if len(bookings) == 1:
            return {
                "name": _("Booking"),
                "type": "ir.actions.act_window",
                "res_model": "hotel.booking",
                "view_mode": "form",
                "res_id": bookings.id,
                "context": {"default_guest_id": self.id},
            }
        return {
            "name": _("Bookings"),
            "type": "ir.actions.act_window",
            "res_model": "hotel.booking",
            "view_mode": "list,kanban,form",
            "domain": [("guest_id", "=", self.id)],
            "context": {"default_guest_id": self.id},
        }
