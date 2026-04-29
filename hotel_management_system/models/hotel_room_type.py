from odoo import fields, models


class HotelRoomType(models.Model):
    _name = "hotel.room.type"
    _description = "Room Type"
    _inherit = ["mail.thread"]
    _order = "name"

    name = fields.Char(required=True, tracking=True)
    description = fields.Text()
    max_adults = fields.Integer(default=2, required=True)
    max_children = fields.Integer(default=0, required=True)
    default_price = fields.Monetary(required=True, default=0.0)
    image_1920 = fields.Image()
    active = fields.Boolean(default=True)

    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company, required=True
    )
    currency_id = fields.Many2one(
        related="company_id.currency_id", store=True, readonly=True
    )
    room_ids = fields.One2many("hotel.room", "room_type_id", string="Rooms")
    rate_plan_ids = fields.One2many("hotel.rate.plan", "room_type_id", string="Rate Plans")
    amenity_ids = fields.Many2many(
        "hotel.amenity",
        "hotel_room_type_amenity_rel",
        "room_type_id",
        "amenity_id",
        string="Amenities",
    )
    service_ids = fields.Many2many(
        "hotel.service",
        "hotel_room_type_service_rel",
        "room_type_id",
        "service_id",
        string="Included Services",
    )

    _sql_constraints = [
        ("hotel_room_type_price_check", "check(default_price >= 0)", "Default price must be positive."),
    ]
