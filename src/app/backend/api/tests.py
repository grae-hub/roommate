import json

from django.test import TestCase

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
