from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("rides", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="trip",
            name="car_brand",
            field=models.CharField(default="", max_length=50, verbose_name="Car brand"),
            preserve_default=False,
        ),
    ]
