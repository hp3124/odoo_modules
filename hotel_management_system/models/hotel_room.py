from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class HotelRoom(models.Model):
    _name = "hotel.room"
    _description = "Hotel Room"
    _inherit = ["mail.thread"]
    _order = "hotel_id, name"

    name = fields.Char("Room Number", required=True, tracking=True)
    hotel_id = fields.Many2one("hotel.hotel", required=True, ondelete="cascade", index=True)
    room_type_id = fields.Many2one("hotel.room.type", tracking=True, index=True)
    capacity = fields.Integer(default=2, required=True)
    price = fields.Monetary(string="Nightly Rate", required=True)
    image_1920 = fields.Image()
    currency_id = fields.Many2one(
        related="hotel_id.currency_id", store=True, readonly=True
    )

    status = fields.Selection(
        [
            ("available", "Available"),
            ("occupied", "Occupied"),
            ("maintenance", "Maintenance"),
            ("cleaning", "Cleaning"),
        ],
        default="available",
        tracking=True,
    )

    active = fields.Boolean(default=True)
    notes = fields.Text()

    booking_ids = fields.One2many("hotel.booking", "room_id")
    booking_line_ids = fields.One2many("hotel.booking.line", "room_id")
    housekeeping_ids = fields.One2many("hotel.housekeeping", "room_id")
    maintenance_ids = fields.One2many("hotel.maintenance", "room_id")
    amenity_ids = fields.Many2many(
        "hotel.amenity",
        "hotel_room_amenity_rel",
        "room_id",
        "amenity_id",
        string="Amenities",
    )
    service_ids = fields.Many2many(
        "hotel.service",
        "hotel_room_service_rel",
        "room_id",
        "service_id",
        string="Available Services",
    )
    current_booking_id = fields.Many2one(
        "hotel.booking", compute="_compute_operational_metrics", string="Current Booking"
    )
    current_booking_display = fields.Char(compute="_compute_operational_metrics")
    active_housekeeping_count = fields.Integer(compute="_compute_operational_metrics")
    active_maintenance_count = fields.Integer(compute="_compute_operational_metrics")

    _sql_constraints = [
        ("room_unique", "unique(hotel_id, name)", "Room must be unique per hotel."),
        ("capacity_check", "check(capacity > 0)", "Capacity must be positive."),
        ("price_check", "check(price >= 0)", "Price must be positive."),
    ]

    @api.constrains("status")
    def _check_status_logic(self):
        for room in self:
            if room.status == "occupied":
                active_booking = self.env["hotel.booking"].search_count([
                    ("status", "=", "checked_in"),
                    "|",
                    ("room_id", "=", room.id),
                    ("line_ids.room_id", "=", room.id),
                ])
                if not active_booking:
                    raise ValidationError(_("Room marked occupied without active check-in."))

    @api.depends(
        "booking_line_ids.booking_id.status",
        "booking_line_ids.booking_id.check_in",
        "booking_line_ids.booking_id.check_out",
        "housekeeping_ids.state",
        "maintenance_ids.state",
    )
    def _compute_operational_metrics(self):
        for room in self:
            current_booking = room.booking_line_ids.filtered(lambda line: line.booking_id.status == "checked_in")[:1].booking_id
            if not current_booking:
                current_booking = room.booking_ids.filtered(lambda booking: booking.status == "checked_in")[:1]
            room.current_booking_id = current_booking
            room.current_booking_display = current_booking.display_name if current_booking else _("No Active Stay")
            room.active_housekeeping_count = len(
                room.housekeeping_ids.filtered(lambda task: task.state in ("draft", "assigned"))
            )
            room.active_maintenance_count = len(
                room.maintenance_ids.filtered(lambda task: task.state in ("draft", "in_progress"))
            )

    @api.onchange("room_type_id")
    def _onchange_room_type_id(self):
        for room in self:
            if room.room_type_id:
                if not room.price:
                    room.price = room.room_type_id.default_price
                room.capacity = room.room_type_id.max_adults + room.room_type_id.max_children
                room.amenity_ids = room.room_type_id.amenity_ids
                room.service_ids = room.room_type_id.service_ids

    def write(self, vals):
        result = super().write(vals)
        if "status" in vals:
            for room in self:
                if room.status == "available":
                    open_cleaning = room.housekeeping_ids.filtered(lambda task: task.state in ("draft", "assigned"))
                    open_maintenance = room.maintenance_ids.filtered(lambda task: task.state in ("draft", "in_progress"))
                    if open_cleaning:
                        open_cleaning.filtered(lambda task: task.task_type in ("cleaning", "deep_cleaning")).write({"state": "done"})
                    if open_maintenance:
                        open_maintenance.filtered(lambda task: task.state == "in_progress").write({"state": "done"})
        return result

    def action_set_available(self):
        for room in self:
            active_booking = self.env["hotel.booking"].search_count([
                ("status", "=", "checked_in"),
                "|",
                ("room_id", "=", room.id),
                ("line_ids.room_id", "=", room.id),
            ])
            if active_booking:
                raise ValidationError(_("A checked-in booking is still linked to this room."))
            room.status = "available"

    def action_set_cleaning(self):
        self.write({"status": "cleaning"})

    def action_set_maintenance(self):
        self.write({"status": "maintenance"})
