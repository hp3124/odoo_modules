from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HotelBookingLine(models.Model):
    _name = "hotel.booking.line"
    _description = "Booking Room Line"
    _order = "booking_id, id"

    booking_id = fields.Many2one("hotel.booking", required=True, ondelete="cascade", index=True)
    hotel_id = fields.Many2one(related="booking_id.hotel_id", store=True, readonly=True)
    room_id = fields.Many2one("hotel.room", required=True, index=True)
    room_type_id = fields.Many2one(related="room_id.room_type_id", store=True, readonly=True)
    guest_count = fields.Integer(default=1, required=True)
    check_in = fields.Datetime(related="booking_id.check_in", store=True, readonly=True)
    check_out = fields.Datetime(related="booking_id.check_out", store=True, readonly=True)
    nights = fields.Integer(related="booking_id.nights", store=True, readonly=True)
    rate_plan_id = fields.Many2one("hotel.rate.plan", string="Rate Plan")
    price_unit = fields.Monetary(required=True, default=0.0)
    subtotal = fields.Monetary(compute="_compute_subtotal", store=True)
    note = fields.Char()
    currency_id = fields.Many2one(related="booking_id.currency_id", store=True, readonly=True)
    folio_line_ids = fields.One2many("hotel.folio.line", "booking_line_id")

    _sql_constraints = [
        ("hotel_booking_line_guest_count_check", "check(guest_count > 0)", "Guest count must be positive."),
        ("hotel_booking_line_price_check", "check(price_unit >= 0)", "Price must be positive."),
    ]

    def name_get(self):
        result = []
        for rec in self:
            label = "%s | %s - %s" % (
                rec.room_id.display_name or _("Room"),
                fields.Datetime.to_string(rec.check_in) if rec.check_in else "",
                fields.Datetime.to_string(rec.check_out) if rec.check_out else "",
            )
            result.append((rec.id, label))
        return result

    @api.depends("price_unit", "nights")
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = rec.price_unit * rec.nights

    @api.onchange("room_id")
    def _onchange_room_id(self):
        for rec in self:
            if rec.room_id:
                rec.price_unit = rec.room_id.price
                if not rec.guest_count:
                    rec.guest_count = rec.room_id.capacity

    @api.onchange("rate_plan_id")
    def _onchange_rate_plan_id(self):
        for rec in self:
            if rec.rate_plan_id:
                rec.price_unit = rec.rate_plan_id.price

    @api.constrains("room_id", "booking_id", "guest_count")
    def _check_line_rules(self):
        for rec in self:
            if rec.room_id.hotel_id != rec.booking_id.hotel_id:
                raise ValidationError(_("Selected room must belong to the same hotel as the booking."))
            if rec.guest_count > rec.room_id.capacity:
                raise ValidationError(_("Guest count cannot exceed room capacity."))
            if rec.rate_plan_id and rec.rate_plan_id.room_type_id != rec.room_type_id:
                raise ValidationError(_("Selected rate plan must match the room type."))
            conflict_count = self.search_count([
                ("id", "!=", rec.id),
                ("room_id", "=", rec.room_id.id),
                ("booking_id.status", "not in", ["cancelled", "checked_out"]),
                ("check_in", "<", rec.check_out),
                ("check_out", ">", rec.check_in),
            ])
            if conflict_count:
                raise ValidationError(_("Room %s is already reserved for this period.") % rec.room_id.display_name)

    def _prepare_folio_line_vals(self, folio):
        self.ensure_one()
        return {
            "folio_id": folio.id,
            "booking_line_id": self.id,
            "name": _("%s stay charge") % self.room_id.display_name,
            "quantity": 1,
            "price_unit": self.subtotal,
        }
