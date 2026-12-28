import json
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from .models import House, User


class HouseMembersTests(TestCase):
    def setUp(self):
        self.ann = User.objects.create(user_email='ann@example.com', user_name='ann')
        self.bob = User.objects.create(user_email='bob@example.com', user_name='bob')
        self.house = House.objects.create(house_name='maple street')
        self.house.house_users.add(self.ann)
        self.house.house_admins.add(self.ann)

    def post(self, url, data):
        return self.client.post(url, json.dumps(data), content_type='application/json')

    def test_add_member_by_username_invites_them(self):
        res = self.post(f'/api/houses/{self.house.id}/users', {'user_name': 'bob'})
        self.assertEqual(res.status_code, 200)
        self.assertIn('bob@example.com', res.json()['house_pending'])
        self.assertNotIn('bob@example.com', res.json()['house_users'])

    def test_add_member_by_email_invites_them(self):
        res = self.post(f'/api/houses/{self.house.id}/users', {'user_email': 'bob@example.com'})
        self.assertEqual(res.status_code, 200)
        self.assertIn('bob@example.com', res.json()['house_pending'])

    def test_invite_already_invited(self):
        self.house.house_pending.add(self.bob)
        res = self.post(f'/api/houses/{self.house.id}/users', {'user_name': 'bob'})
        self.assertEqual(res.status_code, 409)

    def test_accept_invite(self):
        self.house.house_pending.add(self.bob)
        res = self.client.post(f'/api/houses/{self.house.id}/pending/bob@example.com/accept')
        self.assertEqual(res.status_code, 200)
        self.assertIn('bob@example.com', res.json()['house_users'])
        self.assertNotIn('bob@example.com', res.json()['house_pending'])

    def test_accept_without_invite(self):
        res = self.client.post(f'/api/houses/{self.house.id}/pending/bob@example.com/accept')
        self.assertEqual(res.status_code, 404)
        self.assertFalse(self.house.house_users.filter(id=self.bob.id).exists())

    def test_decline_invite(self):
        self.house.house_pending.add(self.bob)
        res = self.client.delete(f'/api/houses/{self.house.id}/pending/bob@example.com')
        self.assertEqual(res.status_code, 200)
        self.assertNotIn('bob@example.com', res.json()['house_pending'])
        self.assertNotIn('bob@example.com', res.json()['house_users'])

    def test_pending_lists(self):
        self.house.house_pending.add(self.bob)
        res = self.client.get('/api/users/bob@example.com/pending-houses')
        self.assertEqual([h['house_id'] for h in res.json()['houses']], [self.house.id])
        res = self.client.get(f'/api/houses/{self.house.id}/pending')
        self.assertEqual([u['user_name'] for u in res.json()['users']], ['bob'])
        res = self.client.get('/api/users/bob@example.com')
        self.assertEqual(res.json()['pending_houses'], [self.house.id])
        self.assertEqual(res.json()['houses'], [])

    def test_username_search(self):
        User.objects.create(user_email='bobby@example.com', user_name='Bobby')
        res = self.client.get('/api/usernames?search=bo')
        self.assertEqual(res.json()['usernames'], ['bob', 'Bobby'])
        res = self.client.get('/api/usernames?search=')
        self.assertEqual(res.json()['usernames'], [])
        res = self.client.get('/api/usernames?search=zz')
        self.assertEqual(res.json()['usernames'], [])

    def test_username_search_limit(self):
        for i in range(8):
            User.objects.create(user_email=f'k{i}@example.com', user_name=f'kim{i}')
        res = self.client.get('/api/usernames?search=kim')
        self.assertEqual(len(res.json()['usernames']), 5)

    def test_cannot_make_non_member_admin(self):
        self.house.house_pending.add(self.bob)
        res = self.post(f'/api/houses/{self.house.id}/admins', {'user_email': 'bob@example.com'})
        self.assertEqual(res.status_code, 400)
        self.assertFalse(self.house.house_admins.filter(id=self.bob.id).exists())

    def test_add_unknown_username(self):
        res = self.post(f'/api/houses/{self.house.id}/users', {'user_name': 'nobody'})
        self.assertEqual(res.status_code, 400)

    def test_add_existing_member(self):
        res = self.post(f'/api/houses/{self.house.id}/users', {'user_name': 'ann'})
        self.assertEqual(res.status_code, 409)

    def test_remove_member(self):
        self.house.house_users.add(self.bob)
        res = self.client.delete(f'/api/houses/{self.house.id}/users/bob@example.com')
        self.assertEqual(res.status_code, 200)
        self.assertNotIn('bob@example.com', res.json()['house_users'])

    def test_remove_admin_member_drops_admin_too(self):
        self.house.house_users.add(self.bob)
        self.house.house_admins.add(self.bob)
        res = self.client.delete(f'/api/houses/{self.house.id}/users/bob@example.com')
        self.assertEqual(res.status_code, 200)
        self.assertNotIn('bob@example.com', res.json()['house_admins'])

    def test_cannot_remove_last_admin_from_house(self):
        res = self.client.delete(f'/api/houses/{self.house.id}/users/ann@example.com')
        self.assertEqual(res.status_code, 400)
        self.assertTrue(self.house.house_users.filter(id=self.ann.id).exists())

    def test_remove_non_member(self):
        res = self.client.delete(f'/api/houses/{self.house.id}/users/bob@example.com')
        self.assertEqual(res.status_code, 404)

    def test_make_and_unmake_admin(self):
        self.house.house_users.add(self.bob)
        res = self.post(f'/api/houses/{self.house.id}/admins', {'user_email': 'bob@example.com'})
        self.assertIn('bob@example.com', res.json()['house_admins'])
        res = self.client.delete(f'/api/houses/{self.house.id}/admins/bob@example.com')
        self.assertEqual(res.status_code, 200)
        self.assertNotIn('bob@example.com', res.json()['house_admins'])
        self.assertIn('bob@example.com', res.json()['house_users'])

    def test_cannot_unmake_last_admin(self):
        res = self.client.delete(f'/api/houses/{self.house.id}/admins/ann@example.com')
        self.assertEqual(res.status_code, 400)


@override_settings(SEED_TEST_DATA=True)
class SeedLocalTests(TestCase):
    def seed(self, **options):
        call_command('seed_local', users=200, houses=40, stdout=StringIO(), **options)

    def test_seeds_users_and_houses(self):
        self.seed()
        self.assertEqual(User.objects.count(), 200)
        self.assertEqual(House.objects.count(), 40)
        self.assertEqual(User.objects.values('user_name').distinct().count(), 200)

    def test_every_house_has_members_and_admins_who_are_members(self):
        self.seed()
        for house in House.objects.all():
            members = set(house.house_users.values_list('id', flat=True))
            admins = set(house.house_admins.values_list('id', flat=True))
            pending = set(house.house_pending.values_list('id', flat=True))
            self.assertGreaterEqual(len(members), 2)
            self.assertTrue(admins)
            self.assertLessEqual(admins, members)
            self.assertFalse(pending & members)

    def test_runs_once(self):
        self.seed()
        self.seed()
        self.assertEqual(User.objects.count(), 200)

    def test_keeps_real_users_and_houses(self):
        # a dev db already has real people in it; the seed adds alongside them
        real = User.objects.create(user_email='real@gmail.com', user_name='maya.chen')
        House.objects.create(house_name='12 maple street')
        self.seed()
        self.assertEqual(User.objects.count(), 201)
        self.assertEqual(User.objects.filter(user_name='maya.chen').get(), real)
        self.assertEqual(House.objects.filter(house_name='12 maple street').count(), 1)

    @override_settings(SEED_TEST_DATA=False)
    def test_refuses_when_not_enabled(self):
        with self.assertRaises(CommandError):
            self.seed()
        self.assertEqual(User.objects.count(), 0)


@override_settings(SEED_TEST_DATA=True)
class AutoJoinTests(TestCase):
    def setUp(self):
        call_command('seed_local', users=100, houses=30, stdout=StringIO())

    def sign_up(self):
        return self.client.post('/api/users', json.dumps({'user_email': 'me@example.com', 'user_name': 'me'}),
                                content_type='application/json')

    @override_settings(AUTO_JOIN_HOUSES=10)
    def test_new_user_joins_ten_houses_four_as_admin(self):
        self.assertEqual(self.sign_up().status_code, 200)
        me = User.objects.get(user_name='me')
        self.assertEqual(me.houses.count(), 10)
        self.assertEqual(me.administered_houses.count(), 4)
        # the houses keep their own admins, so you're never the only one
        for house in me.administered_houses.all():
            self.assertGreater(house.house_admins.count(), 1)

    @override_settings(AUTO_JOIN_HOUSES=10, AUTO_INVITE_HOUSES=3)
    def test_three_of_the_ten_are_invites(self):
        self.sign_up()
        me = User.objects.get(user_name='me')
        self.assertEqual(me.pending_houses.count(), 3)
        self.assertEqual(me.houses.count(), 7)
        self.assertEqual(me.administered_houses.count(), 3)
        # invites are to houses they're not already in
        self.assertFalse(me.pending_houses.filter(house_users=me).exists())

    @override_settings(AUTO_JOIN_HOUSES=10)
    def test_existing_user_with_no_houses_joins_on_lookup(self):
        # a dev account that existed before the seed
        User.objects.create(user_email='me@gmail.com', user_name='me')
        res = self.client.get('/api/users/me@gmail.com')
        self.assertEqual(len(res.json()['houses']), 10)

    @override_settings(AUTO_JOIN_HOUSES=10)
    def test_user_with_a_house_is_left_alone(self):
        me = User.objects.create(user_email='me@gmail.com', user_name='me')
        House.objects.create(house_name='my place').house_users.add(me)
        self.client.get('/api/users/me@gmail.com')
        self.assertEqual(me.houses.count(), 1)

    @override_settings(AUTO_JOIN_HOUSES=10)
    def test_only_joins_seeded_houses(self):
        House.objects.all().delete()
        House.objects.create(house_name='real house').house_users.add(
            User.objects.create(user_email='real@gmail.com', user_name='real'))
        self.sign_up()
        self.assertEqual(User.objects.get(user_name='me').houses.count(), 0)

    def test_off_by_default(self):
        self.sign_up()
        me = User.objects.get(user_name='me')
        self.assertEqual(me.houses.count(), 0)
        self.assertEqual(me.pending_houses.count(), 0)
