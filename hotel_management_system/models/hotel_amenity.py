from odoo import fields, models


class HotelAmenity(models.Model):
    _name = "hotel.amenity"
    _description = "Amenity"
    _order = "name"

    name = fields.Char(required=True)
    description = fields.Text()
    charge_type = fields.Selection(
        [(("included"), "Included"), (("paid"), "Paid")],
        default="included",
        required=True,
    )
    price = fields.Monetary(default=0.0)
    active = fields.Boolean(default=True)

    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company, required=True
    )
    currency_id = fields.Many2one(
        related="company_id.currency_id", store=True, readonly=True
    )
    room_type_ids = fields.Many2many(
        "hotel.room.type",
        "hotel_room_type_amenity_rel",
        "amenity_id",
        "room_type_id",
        string="Room Types",
    )
    room_ids = fields.Many2many(
        "hotel.room",
        "hotel_room_amenity_rel",
        "amenity_id",
        "room_id",
        string="Rooms",
    )
