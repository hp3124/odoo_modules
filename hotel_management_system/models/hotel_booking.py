from collections import defaultdict
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class HotelBooking(models.Model):
    _name = "hotel.booking"
    _description = "Booking"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "check_in desc"

    name = fields.Char(default="New", readonly=True, copy=False, tracking=True)
    hotel_id = fields.Many2one("hotel.hotel", required=True, index=True, tracking=True)
    room_id = fields.Many2one("hotel.room", tracking=True, index=True)
    line_ids = fields.One2many("hotel.booking.line", "booking_id", string="Room Lines")
    guest_id = fields.Many2one("hotel.guest", required=True, index=True, tracking=True)
    folio_ids = fields.One2many("hotel.folio", "booking_id", string="Folios")
    payment_ids = fields.One2many("hotel.payment", "booking_id", string="Payments")

    # Included benefits from room / room type
    available_service_ids = fields.Many2many(
        "hotel.service", compute="_compute_available_service_ids", string="Available Services"
    )
    included_service_ids = fields.Many2many(
        "hotel.service",
        compute="_compute_included_features",
        string="Included Services",
    )
    included_amenity_ids = fields.Many2many(
        "hotel.amenity",
        compute="_compute_included_features",
        string="Included Amenities",
    )

    check_in = fields.Datetime(index=True, tracking=True, readonly=True)
    check_out = fields.Datetime(index=True, tracking=True, readonly=True)
    nights = fields.Integer(string="Number of Nights", default=1, tracking=True)


    adults = fields.Integer(default=1, required=True)
    children = fields.Integer(default=0)
    total_guests = fields.Integer(compute="_compute_total_guests", store=True)

    status = fields.Selection(
        [
            ("draft", "Draft"),
            ("confirmed", "Confirmed"),
            ("checked_in", "Checked In"),
            ("checked_out", "Checked Out"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        tracking=True,
        index=True,
    )
    booking_source = fields.Selection(
        [
            ("direct", "Direct"),
            ("website", "Website"),
            ("phone", "Phone"),
            ("agent", "Travel Agent"),
            ("walkin", "Walk-In"),
        ],
        default="direct",
        tracking=True,
    )
    payment_state = fields.Selection(
        [
            ("pending", "Pending"),
            ("partial", "Partially Paid"),
            ("paid", "Paid"),
        ],
        compute="_compute_payment_metrics",
        store=True,
        tracking=True,
    )

    price_unit = fields.Monetary(string="Nightly Rate")
    amount_total = fields.Monetary(compute="_compute_amount_total", store=True)
    amount_paid = fields.Monetary(compute="_compute_payment_metrics", store=True)
    amount_due = fields.Monetary(compute="_compute_payment_metrics", store=True)
    folio_count = fields.Integer(compute="_compute_document_counts")
    payment_count = fields.Integer(compute="_compute_document_counts")

    company_id = fields.Many2one("res.company", default=lambda self: self.env.company, required=True)
    currency_id = fields.Many2one(related="company_id.currency_id", store=True, readonly=True)

    can_check_in = fields.Boolean(compute="_compute_actions")
    can_check_out = fields.Boolean(compute="_compute_actions")
    internal_note = fields.Text(string="Internal Notes")
    housekeeping_count = fields.Integer(compute="_compute_document_counts")
    available_service_note = fields.Char(compute="_compute_available_service_note")

    _sql_constraints = [
        ("guest_count_valid", "check(adults > 0 and children >= 0)", "Guest count is invalid."),
    ]


    @api.depends("adults", "children")
    def _compute_total_guests(self):
        for rec in self:
            rec.total_guests = rec.adults + rec.children

    @api.depends("line_ids.room_id", "room_id")
    def _compute_available_service_ids(self):
        for rec in self:
            rooms = rec.line_ids.mapped("room_id")
            if rec.room_id:
                rooms |= rec.room_id
            all_active = rec.env["hotel.service"].search([("active", "=", True)])
            if rooms:
                services = rooms.mapped("service_ids") | rooms.mapped("room_type_id.service_ids")
                rec.available_service_ids = services.filtered("active") | all_active.filtered(
                    lambda service: not service.room_ids and not service.room_type_ids
                )
            else:
                rec.available_service_ids = all_active

    @api.depends("line_ids.room_id", "room_id")
    def _compute_included_features(self):
        for rec in self:
            rooms = rec.line_ids.mapped("room_id")
            if rec.room_id:
                rooms |= rec.room_id
            rec.included_service_ids = (rooms.mapped("service_ids") | rooms.mapped("room_type_id.service_ids")).filtered(
                lambda service: service.active and service.charge_type == "included"
            )
            rec.included_amenity_ids = (rooms.mapped("amenity_ids") | rooms.mapped("room_type_id.amenity_ids")).filtered(
                lambda amenity: amenity.active and amenity.charge_type == "included"
            )

    @api.depends("available_service_ids", "line_ids.room_id", "room_id")
    def _compute_available_service_note(self):
        for rec in self:
            room_names = rec.line_ids.mapped("room_id.name")
            if rec.room_id:
                room_names.append(rec.room_id.name)
            room_names = [name for name in room_names if name]
            if room_names:
                rec.available_service_note = _("Included stay benefits for: %s") % ", ".join(sorted(set(room_names)))
            else:
                rec.available_service_note = _("Select a room to load included stay benefits.")

    @api.depends("price_unit", "nights", "line_ids.subtotal")
    def _compute_amount_total(self):
        for rec in self:
            if rec.line_ids:
                rec.amount_total = sum(rec.line_ids.mapped("subtotal"))
            else:
                rec.amount_total = rec.price_unit * rec.nights


    @api.depends("payment_ids", "payment_ids.state", "payment_ids.amount", "amount_total")
    def _compute_payment_metrics(self):
        for rec in self:
            all_payments = rec.payment_ids.filtered(lambda p: p.state != "cancelled")
            posted_payments = all_payments.filtered(lambda p: p.state == "posted")
            
            paid = sum(posted_payments.mapped("amount"))
            created_total = sum(all_payments.mapped("amount"))
            
            due = max(rec.amount_total - created_total, 0.0)
            
            rec.amount_paid = paid
            rec.amount_due = max(rec.amount_total - created_total, 0.0)
            
            if rec.amount_total and paid >= rec.amount_total:
                rec.payment_state = "paid"
            elif paid:
                rec.payment_state = "partial"
            else:
                rec.payment_state = "pending"

    def _compute_document_counts(self):
        for rec in self:
            rec.folio_count = len(rec.folio_ids)
            rec.payment_count = len(rec.payment_ids)
            rec.housekeeping_count = self.env["hotel.housekeeping"].search_count([
                ("booking_id", "=", rec.id),
                ("state", "!=", "cancelled"),
            ])

    @api.depends("status")
    def _compute_actions(self):
        for rec in self:
            rec.can_check_in = rec.status == "confirmed"
            rec.can_check_out = rec.status == "checked_in"

    @api.constrains("check_in", "check_out")
    def _check_dates(self):
        for rec in self:
            if rec.check_in and rec.check_out and rec.check_out <= rec.check_in:
                raise ValidationError(_("Check-out must be after check-in."))

    @api.constrains("hotel_id", "room_id", "line_ids", "adults", "children")
    def _check_booking_consistency(self):
        for rec in self:
            rooms = rec.line_ids.mapped("room_id")
            if rec.room_id:
                rooms |= rec.room_id
            if any(room.hotel_id != rec.hotel_id for room in rooms):
                raise ValidationError(_("All selected rooms must belong to the chosen hotel."))
            if rooms:
                total_capacity = sum(rooms.mapped("capacity"))
                if rec.total_guests > total_capacity:
                    raise ValidationError(
                        _("Total guests exceed the combined capacity of the selected rooms.")
                    )
                
                # Max adults/children validation per room type limits
                max_adults = sum(rooms.mapped("room_type_id.max_adults"))
                max_children = sum(rooms.mapped("room_type_id.max_children"))
                if rec.adults > max_adults:
                    raise ValidationError(_("Selected rooms can only accommodate up to %s adults.") % max_adults)
                if rec.children > max_children:
                    raise ValidationError(_("Selected rooms can only accommodate up to %s children.") % max_children)

            if not rooms:
                raise ValidationError(_("At least one room must be assigned to the booking."))


    def _sync_primary_room(self):
        for rec in self:
            target_room = rec.line_ids[:1].room_id if rec.line_ids else False
            if rec.room_id != target_room:
                super(HotelBooking, rec).write({"room_id": target_room.id if target_room else False})

    def _ensure_booking_line(self):
        BookingLine = self.env["hotel.booking.line"]
        for rec in self:
            if rec.line_ids or not rec.room_id:
                continue
            BookingLine.create({
                "booking_id": rec.id,
                "room_id": rec.room_id.id,
                "guest_count": rec.total_guests or 1,
                "price_unit": rec.price_unit or rec.room_id.price,
            })

    def _compute_payment_state_from_payments(self):
        self.invalidate_recordset(["payment_ids", "amount_total"])
        self._compute_payment_metrics()

    def _create_checkout_housekeeping_tasks(self):
        Housekeeping = self.env["hotel.housekeeping"]
        for rec in self:
            for room in rec.line_ids.mapped("room_id"):
                existing = Housekeeping.search_count([
                    ("booking_id", "=", rec.id),
                    ("room_id", "=", room.id),
                    ("task_type", "=", "cleaning"),
                    ("state", "in", ["draft", "assigned"]),
                ])
                if not existing:
                    Housekeeping.create({
                        "name": _("%s checkout cleaning") % room.display_name,
                        "room_id": room.id,
                        "booking_id": rec.id,
                        "task_type": "cleaning",
                        "scheduled_date": fields.Datetime.now(),
                    })

    @api.model
    def get_dashboard_data(self):
        today = fields.Date.context_today(self)
        labels = []
        booking_map = defaultdict(int)
        revenue_map = defaultdict(float)
        for i in range(6, -1, -1):
            day = fields.Date.subtract(today, days=i)
            labels.append(day.strftime("%d %b"))
            booking_map[day] = 0
            revenue_map[day] = 0.0

        bookings = self.search([("status", "!=", "cancelled")])
        for booking in bookings:
            if booking.check_in:
                day = booking.check_in.date()
                if day in booking_map:
                    booking_map[day] += 1
            for payment in booking.payment_ids.filtered(lambda p: p.state == "posted"):
                if payment.payment_date in revenue_map:
                    revenue_map[payment.payment_date] += payment.amount

        rooms = self.env["hotel.room"].search([])
        available_rooms = len(rooms.filtered(lambda r: r.status == "available"))
        occupied_rooms = len(rooms.filtered(lambda r: r.status == "occupied"))

        now = fields.Datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = now.replace(hour=23, minute=59, second=59, microsecond=0)
        today_bookings = self.search_count([
            ("check_in", ">=", fields.Datetime.to_string(today_start)),
            ("check_in", "<=", fields.Datetime.to_string(today_end)),
        ])
        week_bookings = self.search_count([
            ("check_in", ">=", fields.Date.subtract(today, days=6)),
        ])
        total_revenue = sum(
            self.env["hotel.payment"].search([("state", "=", "posted")]).mapped("amount")
        )
        pending_amount = sum(self.search([("status", "!=", "cancelled")]).mapped("amount_due"))
        arrivals = self.search_count([
            ("status", "in", ["confirmed", "checked_in"]),
            ("check_in", ">=", fields.Datetime.to_string(today_start)),
            ("check_in", "<=", fields.Datetime.to_string(today_end)),
        ])
        departures = self.search_count([
            ("status", "=", "checked_in"),
            ("check_out", ">=", fields.Datetime.to_string(today_start)),
            ("check_out", "<=", fields.Datetime.to_string(today_end)),
        ])
        recent_bookings = self.search([], limit=5, order="check_in desc")

        status_labels = ["Available", "Occupied", "Maintenance", "Cleaning"]
        status_values = [
            len(rooms.filtered(lambda r: r.status == "available")),
            len(rooms.filtered(lambda r: r.status == "occupied")),
            len(rooms.filtered(lambda r: r.status == "maintenance")),
            len(rooms.filtered(lambda r: r.status == "cleaning")),
        ]

        return {
            "kpis": {
                "daily_bookings": today_bookings,
                "weekly_bookings": week_bookings,
                "occupancy_rate": round((occupied_rooms / len(rooms) * 100.0), 1) if rooms else 0.0,
                "revenue": total_revenue,
                "available_rooms": available_rooms,
                "total_rooms": len(rooms),
                "arrivals": arrivals,
                "departures": departures,
                "pending_amount": pending_amount,
            },
            "charts": {
                "booking_trend": {
                    "labels": labels,
                    "values": [booking_map[fields.Date.subtract(today, days=i)] for i in range(6, -1, -1)],
                },
                "revenue_analytics": {
                    "labels": labels,
                    "values": [revenue_map[fields.Date.subtract(today, days=i)] for i in range(6, -1, -1)],
                },
                "room_status_distribution": {
                    "labels": status_labels,
                    "values": status_values,
                },
            },
            "recent_bookings": [
                {
                    "name": booking.name,
                    "guest": booking.guest_id.name or "",
                    "hotel": booking.hotel_id.name or "",
                    "room": ", ".join(booking.line_ids.mapped("room_id.name")) or booking.room_id.name or "",
                    "status": dict(booking._fields["status"].selection).get(booking.status, booking.status),
                    "amount_due": booking.amount_due,
                }
                for booking in recent_bookings
            ],
        }

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("hotel.booking")
            if vals.get("room_id") and not vals.get("price_unit"):
                vals["price_unit"] = self.env["hotel.room"].browse(vals["room_id"]).price
        records = super().create(vals_list)
        records._ensure_booking_line()
        records._sync_primary_room()
        return records

    def write(self, vals):
        res = super().write(vals)
        if "room_id" in vals:
            for rec in self.filtered("room_id"):
                if not rec.price_unit:
                    super(HotelBooking, rec).write({"price_unit": rec.room_id.price})
        self._ensure_booking_line()
        self._sync_primary_room()
        return res

    def action_confirm(self):
        for rec in self:
            if not rec.line_ids and not rec.room_id:
                raise UserError(_("Please assign at least one room before confirming."))
            rec._ensure_booking_line()
            if not rec.room_id and rec.line_ids:
                rec.room_id = rec.line_ids[0].room_id
            rec.status = "confirmed"

    def action_check_in(self):
        for rec in self:
            if rec.status != "confirmed":
                raise UserError(_("Only confirmed bookings can check in."))
            if any(room.status != "available" for room in rec.line_ids.mapped("room_id")):
                raise UserError(_("All assigned rooms must be available before check-in."))
            if not rec.folio_ids.filtered(lambda folio: folio.status != "cancelled"):
                rec.action_create_folio()
            rec.status = "checked_in"
            rec.check_in = fields.Datetime.now()
            rec.line_ids.mapped("room_id").write({"status": "occupied"})

    def action_check_out(self):
        for rec in self:
            if rec.status != "checked_in":
                raise UserError(_("Only checked-in bookings can check out."))
            rec.status = "checked_out"
            rec.check_out = fields.Datetime.now()
            rec.line_ids.mapped("room_id").write({"status": "cleaning"})
            rec._create_checkout_housekeeping_tasks()

    def action_cancel(self):
        for rec in self:
            rec.status = "cancelled"
            for room in rec.line_ids.mapped("room_id").filtered(lambda room: room.status == "occupied"):
                active = self.search_count([
                    ("id", "!=", rec.id),
                    ("status", "=", "checked_in"),
                    "|",
                    ("room_id", "=", room.id),
                    ("line_ids.room_id", "=", room.id),
                ])
                if not active:
                    room.status = "available"

    def action_reset_draft(self):
        for rec in self:
            if rec.status == "checked_out":
                raise UserError(_("Checked-out bookings cannot be moved back to draft."))
            # Reset room status if it was occupied by this booking
            if rec.status == "checked_in":
                for room in rec.line_ids.mapped("room_id"):
                    room.status = "available"
            rec.write({
                "status": "draft",
                "check_in": False,
                "check_out": False,
            })


    def action_create_folio(self):
        self.ensure_one()
        existing = self.folio_ids.filtered(lambda f: f.status != "cancelled")
        if existing:
            return self.action_view_folio()
        folio = self.env["hotel.folio"].create({"booking_id": self.id})
        folio.action_populate_from_booking()
        return {
            "type": "ir.actions.act_window",
            "name": _("Folio"),
            "res_model": "hotel.folio",
            "view_mode": "form",
            "res_id": folio.id,
        }

    def action_register_payment(self):
        self.ensure_one()
        latest_folio = self.folio_ids.filtered(lambda folio: folio.status != "cancelled").sorted(
            key=lambda folio: folio.id, reverse=True
        )[:1]
        return {
            "type": "ir.actions.act_window",
            "name": _("Register Payment"),
            "res_model": "hotel.payment",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_booking_id": self.id,
                "default_folio_id": latest_folio.id if latest_folio else False,
                "default_amount": self.amount_due,
                "default_name": _("%s Payment") % (latest_folio.name if latest_folio else self.name),
            },
        }

    def action_view_folio(self):
        self.ensure_one()
        folios = self.folio_ids.filtered(lambda folio: folio.status != "cancelled").sorted(key=lambda folio: folio.id, reverse=True)
        if len(folios) == 1:
            return {
                "name": _("Folio"),
                "type": "ir.actions.act_window",
                "res_model": "hotel.folio",
                "view_mode": "form",
                "res_id": folios.id,
                "context": {"default_booking_id": self.id},
            }
        return {
            "name": _("Folios"),
            "type": "ir.actions.act_window",
            "res_model": "hotel.folio",
            "view_mode": "list,form",
            "domain": [("booking_id", "=", self.id)],
            "context": {"default_booking_id": self.id},
        }

    def action_view_payments(self):
        self.ensure_one()
        payments = self.payment_ids.sorted(key=lambda payment: (payment.payment_date or fields.Date.today(), payment.id), reverse=True)
        if len(payments) == 1:
            return {
                "name": _("Payment"),
                "type": "ir.actions.act_window",
                "res_model": "hotel.payment",
                "view_mode": "form",
                "res_id": payments.id,
                "context": {"default_booking_id": self.id},
            }
        return {
            "name": _("Payments"),
            "type": "ir.actions.act_window",
            "res_model": "hotel.payment",
            "view_mode": "list,form",
            "domain": [("booking_id", "=", self.id)],
            "context": {"default_booking_id": self.id},
        }

    def action_view_housekeeping(self):
        self.ensure_one()
        tasks = self.env["hotel.housekeeping"].search([("booking_id", "=", self.id), ("state", "!=", "cancelled")], order="scheduled_date desc, id desc")
        if len(tasks) == 1:
            return {
                "name": _("Housekeeping"),
                "type": "ir.actions.act_window",
                "res_model": "hotel.housekeeping",
                "view_mode": "form",
                "res_id": tasks.id,
                "context": {"default_booking_id": self.id},
            }
        return {
            "name": _("Housekeeping"),
            "type": "ir.actions.act_window",
            "res_model": "hotel.housekeeping",
            "view_mode": "list,form",
            "domain": [("booking_id", "=", self.id)],
            "context": {"default_booking_id": self.id},
        }
    def unlink(self):
        for rec in self:
            if rec.status not in ("draft", "cancelled"):
                raise UserError(_("You cannot delete a booking that is not in Draft or Cancelled state."))
        return super().unlink()
