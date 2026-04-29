from odoo import api, fields, models


class HotelRatePlan(models.Model):
    _name = "hotel.rate.plan"
    _description = "Rate Plan"
    _inherit = ["mail.thread"]
    _order = "hotel_id, name"

    name = fields.Char(required=True, tracking=True)
    hotel_id = fields.Many2one("hotel.hotel", required=True, index=True, tracking=True)
    room_type_id = fields.Many2one("hotel.room.type", required=True, index=True, tracking=True)
    board_type = fields.Selection(
        [
            ("room_only", "Room Only"),
            ("breakfast", "Breakfast Included"),
            ("half_board", "Half Board"),
            ("full_board", "Full Board"),
        ],
        default="room_only",
        required=True,
    )
    price = fields.Monetary(required=True, default=0.0)
    min_nights = fields.Integer(default=1, required=True)

    cancellation_policy = fields.Text()
    active = fields.Boolean(default=True)

    company_id = fields.Many2one(related="hotel_id.company_id", store=True, readonly=True)
    currency_id = fields.Many2one(related="hotel_id.currency_id", store=True, readonly=True)

    _sql_constraints = [
        ("hotel_rate_plan_price_check", "check(price >= 0)", "Rate must be positive."),
        ("hotel_rate_plan_min_nights_check", "check(min_nights > 0)", "Minimum nights must be positive."),
    ]

    @api.onchange("room_type_id")
    def _onchange_room_type_id(self):
        for rec in self:
            if rec.room_type_id and not rec.price:
                rec.price = rec.room_type_id.default_price
