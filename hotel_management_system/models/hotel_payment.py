from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class HotelPayment(models.Model):
    _name = "hotel.payment"
    _description = "Hotel Payment"
    _order = "payment_date desc, id desc"

    name = fields.Char(default="New", required=True, readonly=True, copy=False)
    booking_id = fields.Many2one("hotel.booking", ondelete="cascade", index=True)
    folio_id = fields.Many2one("hotel.folio", ondelete="cascade", index=True)
    guest_id = fields.Many2one(related="booking_id.guest_id", store=True, readonly=True)
    payment_date = fields.Date(default=fields.Date.context_today, required=True)
    payment_method = fields.Selection(
        [
            ("cash", "Cash"),
            ("card", "Card"),
            ("upi", "UPI"),
            ("bank", "Bank Transfer"),
            ("other", "Other"),
        ],
        default="cash",
        required=True,
    )
    amount = fields.Monetary(required=True)
    reference = fields.Char()
    note = fields.Text()
    state = fields.Selection(
        [("draft", "Draft"), ("posted", "Posted"), ("cancelled", "Cancelled")],
        default="draft",
        required=True,
    )
    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company, required=True
    )
    currency_id = fields.Many2one(
        related="company_id.currency_id", store=True, readonly=True
    )

    _sql_constraints = [
        ("hotel_payment_amount_check", "check(amount > 0)", "Payment amount must be positive."),
    ]

    @api.onchange("folio_id")
    def _onchange_folio_id(self):
        for rec in self:
            if rec.folio_id:
                rec.booking_id = rec.folio_id.booking_id
                rec.name = _("%s Payment") % rec.folio_id.name

    @api.onchange("booking_id")
    def _onchange_booking_id(self):
        for rec in self:
            if rec.booking_id and not rec.folio_id:
                latest_folio = rec.booking_id.folio_ids.filtered(lambda folio: folio.status != "cancelled").sorted(
                    key=lambda folio: folio.id, reverse=True
                )[:1]
                rec.folio_id = latest_folio
            if rec.folio_id:
                rec.name = _("%s Payment") % rec.folio_id.name
            elif rec.booking_id:
                rec.name = _("%s Payment") % rec.booking_id.name

    @api.constrains("amount")
    def _check_amount(self):
        for rec in self:
            if rec.amount <= 0:
                raise ValidationError(_("Payment amount must be greater than zero."))

    @api.constrains("booking_id", "folio_id")
    def _check_links(self):
        for rec in self:
            if not rec.booking_id and not rec.folio_id:
                raise UserError(_("A payment must be linked to a booking or a folio."))
            if rec.folio_id and rec.booking_id and rec.folio_id.booking_id != rec.booking_id:
                raise UserError(_("Selected folio must belong to the same booking."))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("hotel.payment") or "New"
            if vals.get("folio_id") and not vals.get("booking_id"):
                vals["booking_id"] = self.env["hotel.folio"].browse(vals["folio_id"]).booking_id.id
            if not vals.get("folio_id") and vals.get("booking_id"):
                latest_folio = self.env["hotel.booking"].browse(vals["booking_id"]).folio_ids.filtered(
                    lambda folio: folio.status != "cancelled"
                ).sorted(key=lambda folio: folio.id, reverse=True)[:1]
                if latest_folio:
                    vals["folio_id"] = latest_folio.id
        return super().create(vals_list)


    def write(self, vals):
        if vals.get("folio_id") and not vals.get("booking_id"):
            vals["booking_id"] = self.env["hotel.folio"].browse(vals["folio_id"]).booking_id.id
        return super().write(vals)

    def action_post(self):
        for rec in self:
            due = rec.folio_id.amount_due if rec.folio_id else rec.booking_id.amount_due
            if due and rec.amount - due > 0.0001:
                raise UserError(_("Payment amount cannot be greater than the outstanding balance."))
        self.write({"state": "posted"})
        self.mapped("booking_id")._compute_payment_state_from_payments()

    def action_cancel(self):
        self.write({"state": "cancelled"})
        self.mapped("booking_id")._compute_payment_state_from_payments()

    def action_reset_draft(self):
        self.write({"state": "draft"})
        self.mapped("booking_id")._compute_payment_state_from_payments()
