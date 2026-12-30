import {patch} from "@web/core/utils/patch";

import {PaymentForm} from "@payment/interactions/payment_form";

patch(PaymentForm.prototype, {
    /**
     * Redirect to Redsys to pay with a saved card, so that 3-D Secure applies.
     *
     * @override method from @payment/interactions/payment_form
     * @private
     * @param {String} providerCode - The code of the selected payment option's provider.
     * @param {Number} paymentOptionId - The id of the selected payment option.
     * @param {String} paymentMethodCode - The code of the selected payment method, if any.
     * @param {Object} processingValues - The processing values of the transaction.
     * @returns {void}
     */
    _processTokenFlow(
        providerCode,
        paymentOptionId,
        paymentMethodCode,
        processingValues
    ) {
        if (providerCode === "redsys" && processingValues.redirect_form_html) {
            this._processRedirectFlow(...arguments);
        } else {
            super._processTokenFlow(...arguments);
        }
    },
});
