from django.db.models.signals import post_save
from django.contrib.auth.models import User
from django.contrib.auth.models import Group


from .models import Customer

def customer_profile(sender, instance, created, raw=False, **kwargs):
	if raw:
		return

	if instance.is_superuser:
		group, _ = Group.objects.get_or_create(name='admin')
		instance.groups.add(group)
		return

	if created:
		group, _ = Group.objects.get_or_create(name='customer')
		instance.groups.add(group)
		Customer.objects.get_or_create(
			user=instance,
			defaults={'name': instance.username},
		)

post_save.connect(customer_profile, sender=User)