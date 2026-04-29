from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HotelHotel(models.Model):
    _name = "hotel.hotel"
    _description = "Hotel"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"

    name = fields.Char(required=True, tracking=True)
    code = fields.Char(required=True, copy=False, index=True, tracking=True)
    address = fields.Text()
    phone = fields.Char()
    email = fields.Char()

    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company, required=True
    )
    currency_id = fields.Many2one(
        related="company_id.currency_id", store=True, readonly=True
    )

    active = fields.Boolean(default=True)

    room_ids = fields.One2many("hotel.room", "hotel_id")
    booking_ids = fields.One2many("hotel.booking", "hotel_id")
    folio_ids = fields.One2many("hotel.folio", "hotel_id")

    room_count = fields.Integer(compute="_compute_metrics", store=True)
    occupied_room_count = fields.Integer(compute="_compute_metrics", store=True)
    booking_count = fields.Integer(compute="_compute_metrics", store=True)
    folio_count = fields.Integer(compute="_compute_metrics", store=True)

    _sql_constraints = [
        ("hotel_code_unique", "unique(code)", "Hotel code must be unique."),
    ]

    @api.depends("room_ids.status", "booking_ids.status", "folio_ids")
    def _compute_metrics(self):
        for hotel in self:
            rooms = hotel.room_ids
            occupied_room_ids = set(
                hotel.booking_ids.filtered(lambda booking: booking.status == "checked_in").mapped("line_ids.room_id").ids
            )
            occupied_room_ids |= set(
                hotel.booking_ids.filtered(lambda booking: booking.status == "checked_in" and booking.room_id).mapped("room_id").ids
            )
            occupied = rooms.filtered(lambda room: room.id in occupied_room_ids or room.status == "occupied")
            hotel.room_count = len(rooms)
            hotel.occupied_room_count = len(occupied)
            hotel.booking_count = len(hotel.booking_ids.filtered(lambda booking: booking.status != "cancelled"))
            hotel.folio_count = len(hotel.folio_ids)

    @api.constrains("email")
    def _check_email(self):
        for rec in self:
            if rec.email and "@" not in rec.email:
                raise ValidationError(_("Invalid email format."))

    def action_view_rooms(self):
        self.ensure_one()
        rooms = self.room_ids.sorted(key=lambda room: (room.name or "", room.id))
        if len(rooms) == 1:
            return {
                "name": _("Room"),
                "type": "ir.actions.act_window",
                "res_model": "hotel.room",
                "view_mode": "form",
                "res_id": rooms.id,
                "context": {"default_hotel_id": self.id},
            }
        return {
            "name": _("Rooms"),
            "type": "ir.actions.act_window",
            "res_model": "hotel.room",
            "view_mode": "list,kanban,form",
            "domain": [("hotel_id", "=", self.id)],
            "context": {"default_hotel_id": self.id},
        }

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
                "context": {"default_hotel_id": self.id},
            }
        return {
            "name": _("Bookings"),
            "type": "ir.actions.act_window",
            "res_model": "hotel.booking",
            "view_mode": "list,kanban,form,pivot,graph",
            "domain": [("hotel_id", "=", self.id)],
            "context": {"default_hotel_id": self.id},
        }

    def action_view_folios(self):
        self.ensure_one()
        folios = self.folio_ids.sorted(key=lambda folio: folio.id, reverse=True)
        if len(folios) == 1:
            return {
                "name": _("Folio"),
                "type": "ir.actions.act_window",
                "res_model": "hotel.folio",
                "view_mode": "form",
                "res_id": folios.id,
                "context": {"default_hotel_id": self.id},
            }
        return {
            "name": _("Folios"),
            "type": "ir.actions.act_window",
            "res_model": "hotel.folio",
            "view_mode": "list,form,pivot,graph",
            "domain": [("hotel_id", "=", self.id)],
            "context": {"default_hotel_id": self.id},
        }
