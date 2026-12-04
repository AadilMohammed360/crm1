from django.contrib.auth.models import User
from django.http import HttpResponse
from django.test import RequestFactory, TestCase

from .decorators import admin_only
from .models import Customer


class UserProvisioningTests(TestCase):
    def test_superuser_is_assigned_admin_group_without_customer_profile(self):
        user = User.objects.create_superuser(
            username='administrator',
            email='admin@example.com',
            password='test-password',
        )

        self.assertTrue(user.groups.filter(name='admin').exists())
        self.assertFalse(Customer.objects.filter(user=user).exists())
        request = RequestFactory().get('/')
        request.user = user
        response = admin_only(lambda request: HttpResponse('ok'))(request)
        self.assertEqual(response.status_code, 200)

    def test_regular_user_gets_customer_group_and_profile(self):
        user = User.objects.create_user(
            username='customer',
            email='customer@example.com',
            password='test-password',
        )

        self.assertTrue(user.groups.filter(name='customer').exists())
        self.assertTrue(Customer.objects.filter(user=user, name='customer').exists())

    def test_saving_existing_superuser_repairs_missing_admin_group(self):
        user = User(
            username='existing-admin',
            is_staff=True,
            is_superuser=True,
        )
        user.set_password('test-password')
        User.objects.bulk_create([user])

        user.save()

        self.assertTrue(user.groups.filter(name='admin').exists())

    def test_admin_only_returns_forbidden_for_user_without_role(self):
        user = User.objects.create_user(
            username='unassigned',
            password='test-password',
        )
        user.groups.clear()
        request = RequestFactory().get('/')
        request.user = user

        response = admin_only(lambda request: HttpResponse('ok'))(request)

        self.assertEqual(response.status_code, 403)
