from decimal import Decimal

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("sales", "0002_customerpayment_reversal_reason_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="customerreturn",
            name="refund_paid_out",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0.00"),
                help_text="Cash handed back to the customer for a REFUND on an already-paid order.",
                max_digits=14,
            ),
        ),
    ]
