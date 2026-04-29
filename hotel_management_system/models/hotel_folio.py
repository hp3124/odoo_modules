from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class HotelFolio(models.Model):
    _name = "hotel.folio"
    _description = "Guest Folio"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(default="New", readonly=True, copy=False, tracking=True)
    booking_id = fields.Many2one("hotel.booking", required=True, ondelete="cascade", index=True, tracking=True)
    hotel_id = fields.Many2one(related="booking_id.hotel_id", store=True, readonly=True)
    guest_id = fields.Many2one(related="booking_id.guest_id", store=True, readonly=True)
    booking_line_ids = fields.One2many(related="booking_id.line_ids", readonly=True)
    line_ids = fields.One2many("hotel.folio.line", "folio_id", string="All Charges")
    stay_line_ids = fields.One2many(
        "hotel.folio.line", "folio_id", string="Stay Charges", domain=[("booking_line_id", "!=", False)]
    )
    service_line_ids = fields.One2many(
        "hotel.folio.line", "folio_id", string="Service Charges", domain=[("service_id", "!=", False)]
    )
    amenity_line_ids = fields.One2many(
        "hotel.folio.line", "folio_id", string="Amenity Charges", domain=[("amenity_id", "!=", False)]
    )

    payment_ids = fields.One2many("hotel.payment", "folio_id", string="Payments")
    payment_count = fields.Integer(compute="_compute_payment_count")
    booking_amount_total = fields.Monetary(related="booking_id.amount_total", store=True, readonly=True)
    status = fields.Selection(
        [
            ("draft", "Draft"),
            ("open", "Open"),
            ("paid", "Paid"),
            ("cancelled", "Cancelled"),
        ],
        default="draft",
        required=True,
        tracking=True,
    )
    amount_total = fields.Monetary(compute="_compute_amount_total", store=True)
    amount_paid = fields.Monetary(compute="_compute_payment_metrics", store=True)
    amount_due = fields.Monetary(compute="_compute_payment_metrics", store=True)
    company_id = fields.Many2one(related="booking_id.company_id", store=True, readonly=True)
    currency_id = fields.Many2one(related="booking_id.currency_id", store=True, readonly=True)
    note = fields.Text()

    @api.depends("payment_ids")
    def _compute_payment_count(self):
        for rec in self:
            rec.payment_count = len(rec.payment_ids)

    @api.depends("line_ids.subtotal")
    def _compute_amount_total(self):
        for rec in self:
            rec.amount_total = sum(rec.line_ids.mapped("subtotal"))

    @api.depends("payment_ids.state", "payment_ids.amount", "amount_total")
    def _compute_payment_metrics(self):
        for rec in self:
            all_payments = rec.payment_ids.filtered(lambda p: p.state != "cancelled")
            posted_payments = all_payments.filtered(lambda p: p.state == "posted")
            
            paid = sum(posted_payments.mapped("amount"))
            created_total = sum(all_payments.mapped("amount"))
            
            rec.amount_paid = paid
            rec.amount_due = max(rec.amount_total - created_total, 0.0)
            
            if rec.amount_total and paid >= rec.amount_total:
                rec.status = "paid"
            elif rec.status == "paid" and rec.amount_due > 0:
                rec.status = "open"

    @api.constrains("booking_id", "line_ids")
    def _check_folio_lines(self):
        for rec in self:
            if any(line.booking_line_id and line.booking_line_id.booking_id != rec.booking_id for line in rec.line_ids):
                raise ValidationError(_("Folio charges must belong to the same booking."))

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = seq.next_by_code("hotel.folio") or _("New")
        folios = super().create(vals_list)
        for folio in folios.filtered(lambda rec: rec.booking_id and not rec.line_ids):
            folio.action_populate_from_booking()
        return folios

    def action_populate_from_booking(self):
        for rec in self:
            if not rec.booking_id:
                continue
            existing_booking_lines = set(rec.line_ids.mapped("booking_line_id").ids)
            existing_services = set(rec.line_ids.mapped("service_id").ids)
            existing_amenities = set(rec.line_ids.mapped("amenity_id").ids)
            commands = []
            for booking_line in rec.booking_id.line_ids:
                if booking_line.id in existing_booking_lines:
                    continue
                commands.append((0, 0, booking_line._prepare_folio_line_vals(rec)))
            for service in rec.booking_id.included_service_ids:
                if service.id in existing_services:
                    continue
                commands.append((0, 0, {
                    "service_id": service.id,
                    "name": service.name,
                    "quantity": 1,
                    "price_unit": service.sale_price,
                }))
            for amenity in rec.booking_id.included_amenity_ids:
                if amenity.id in existing_amenities:
                    continue
                commands.append((0, 0, {
                    "amenity_id": amenity.id,
                    "name": amenity.name,
                    "quantity": 1,
                    "price_unit": amenity.price,
                }))
            if commands:
                rec.write({"line_ids": commands})

    def action_open(self):
        self.write({"status": "open"})

    def action_register_payment(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Register Payment"),
            "res_model": "hotel.payment",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_booking_id": self.booking_id.id,
                "default_folio_id": self.id,
                "default_amount": self.amount_due,
                "default_name": _("%s Payment") % self.name,
            },
        }

    def action_mark_paid(self):
        for rec in self:
            if rec.amount_due > 0:
                payment = self.env["hotel.payment"].create({
                    "name": _("%s Payment") % rec.name,
                    "booking_id": rec.booking_id.id,
                    "folio_id": rec.id,
                    "amount": rec.amount_due,
                    "payment_method": "cash",
                })
                payment.action_post()
            rec.status = "paid"
            rec.booking_id._compute_payment_state_from_payments()

    def action_cancel(self):
        self.write({"status": "cancelled"})

    def action_reset_draft(self):
        self.write({"status": "draft"})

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
                "context": {"default_booking_id": self.booking_id.id, "default_folio_id": self.id},
            }
        return {
            "name": _("Payments"),
            "type": "ir.actions.act_window",
            "res_model": "hotel.payment",
            "view_mode": "list,form",
            "domain": [("folio_id", "=", self.id)],
            "context": {"default_booking_id": self.booking_id.id, "default_folio_id": self.id},
        }


class HotelFolioLine(models.Model):
    _name = "hotel.folio.line"
    _description = "Folio Charge Line"
    _order = "folio_id, id"

    folio_id = fields.Many2one("hotel.folio", required=True, ondelete="cascade", index=True)
    booking_line_id = fields.Many2one("hotel.booking.line", index=True)
    service_id = fields.Many2one("hotel.service", index=True)
    amenity_id = fields.Many2one("hotel.amenity", index=True)
    name = fields.Char(required=True, default=lambda self: _("Charge"))
    quantity = fields.Float(default=1.0, required=True)
    price_unit = fields.Monetary(required=True, default=0.0)
    subtotal = fields.Monetary(compute="_compute_subtotal", store=True)
    currency_id = fields.Many2one(related="folio_id.currency_id", store=True, readonly=True)

    _sql_constraints = [
        ("hotel_folio_line_quantity_check", "check(quantity > 0)", "Quantity must be positive."),
        ("hotel_folio_line_price_check", "check(price_unit >= 0)", "Unit price must be positive."),
    ]

    @api.depends("quantity", "price_unit")
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = rec.quantity * rec.price_unit

    @api.onchange("booking_line_id")
    def _onchange_booking_line_id(self):
        for rec in self:
            if rec.booking_line_id:
                rec.name = _("%s stay charge") % rec.booking_line_id.room_id.display_name
                rec.price_unit = rec.booking_line_id.subtotal
                rec.quantity = 1

    @api.onchange("service_id")
    def _onchange_service_id(self):
        for rec in self:
            if rec.service_id:
                rec.name = rec.service_id.name
                rec.price_unit = rec.service_id.sale_price

    @api.onchange("amenity_id")
    def _onchange_amenity_id(self):
        for rec in self:
            if rec.amenity_id:
                rec.name = rec.amenity_id.name
                rec.price_unit = rec.amenity_id.price
