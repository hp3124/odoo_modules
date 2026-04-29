from odoo import fields, models


class HotelService(models.Model):
    _name = "hotel.service"
    _description = "Service"
    _inherit = ["mail.thread"]
    _order = "name"

    name = fields.Char(required=True, tracking=True)
    service_type = fields.Selection(
        [
            ("food", "Food & Beverage"),
            ("laundry", "Laundry"),
            ("transport", "Transport"),
            ("spa", "Spa & Wellness"),
            ("other", "Other"),
        ],
        default="other",
        required=True,
    )
    sale_price = fields.Monetary(required=True, default=0.0)
    image_1920 = fields.Image()
    charge_type = fields.Selection(
        [("included", "Included"), ("paid", "Paid")],
        default="paid",
        required=True,
    )
    active = fields.Boolean(default=True)
    note = fields.Text()

    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company, required=True
    )
    currency_id = fields.Many2one(
        related="company_id.currency_id", store=True, readonly=True
    )
    booking_ids = fields.Many2many(
        "hotel.booking",
        "hotel_booking_service_rel",
        "service_id",
        "booking_id",
        string="Bookings",
    )
    room_type_ids = fields.Many2many(
        "hotel.room.type",
        "hotel_room_type_service_rel",
        "service_id",
        "room_type_id",
        string="Room Types",
    )
    room_ids = fields.Many2many(
        "hotel.room",
        "hotel_room_service_rel",
        "service_id",
        "room_id",
        string="Rooms",
    )
    folio_line_ids = fields.One2many("hotel.folio.line", "service_id")

    _sql_constraints = [
        ("hotel_service_price_check", "check(sale_price >= 0)", "Service price must be positive."),
    ]
