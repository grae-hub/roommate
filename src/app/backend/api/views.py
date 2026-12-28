import base64
import json

from django.conf import settings

from django.db import IntegrityError
from django.db.models.functions import Lower
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from .management.commands.seed_local import SEED_EMAIL_DOMAIN
from .models import House, User

USER_REQUIRED_FIELDS = [
    'user_email',
    'user_name',
]
HOUSE_REQUIRED_FIELDS = [
    'house_name',
    'user_email'
]
# most usernames a lookup returns
USERNAME_SEARCH_LIMIT = 5


def missing_fields(data, required):
    return [field for field in required if not data.get(field)]


def decode_alb_oidc_data(header_value):
    payload_b64 = header_value.split('.')[1]
    padded = payload_b64 + '=' * (-len(payload_b64) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))


def serialize_user(user):
    return {
        'user_email': user.user_email,
        'user_name': user.user_name,
        'houses': list(user.houses.values_list('id', flat=True)),
        'administered_houses': list(user.administered_houses.values_list('id', flat=True)),
        'pending_houses': list(user.pending_houses.values_list('id', flat=True)),
    }


@method_decorator(csrf_exempt, name='dispatch')
class WhoAmIView(View):
    # the authenticated user's email, as the alb identified them
    def get(self, request):
        oidc_data = request.headers.get('X-Amzn-Oidc-Data')
        if not oidc_data:
            return JsonResponse({'error': 'not authenticated'}, status=401)
        claims = decode_alb_oidc_data(oidc_data)
        return JsonResponse({'email': claims['email']})


def serialize_house(house):
    return {
        'house_id': house.id,
        'house_name': house.house_name,
        'house_users': list(house.house_users.values_list('user_email', flat=True)),
        'house_admins': list(house.house_admins.values_list('user_email', flat=True)),
        'house_pending': list(house.house_pending.values_list('user_email', flat=True)),
    }


# local and dev: gives a user with no houses some seeded ones, so there's something to look at.
# runs on sign-up and whenever the app looks the user up, so it covers existing dev accounts too.
# they get AUTO_JOIN_HOUSES houses in all: AUTO_INVITE_HOUSES of them as pending invites, the
# rest as a member (admin of the first 40%, alongside the houses' own admins)
def auto_join_houses(user):
    total = settings.AUTO_JOIN_HOUSES
    if total <= 0 or user.houses.exists():
        return
    seeded = House.objects.filter(house_users__user_email__endswith=f'@{SEED_EMAIL_DOMAIN}').values('id')
    houses = list(House.objects.filter(id__in=seeded).exclude(house_pending=user).order_by('?')[:total])
    invite_count = min(settings.AUTO_INVITE_HOUSES, len(houses))
    joined, invited = houses[invite_count:], houses[:invite_count]
    admin_count = round(len(joined) * 0.4)
    for i, house in enumerate(joined):
        house.house_users.add(user)
        if i < admin_count:
            house.house_admins.add(user)
    for house in invited:
        house.house_pending.add(user)


def is_last_admin(house, user):
    admins = house.house_admins.all()
    return len(admins) == 1 and admins[0].id == user.id
@method_decorator(csrf_exempt, name='dispatch')
class UsersView(View):
    # list every user
    def get(self, request):
        users = User.objects.all()
        return JsonResponse({'users': [serialize_user(user) for user in users]})

    # create a user with no houses
    def post(self, request):
        data = json.loads(request.body)
        missing = missing_fields(data, USER_REQUIRED_FIELDS)
        if missing:
            return JsonResponse({'error': f'missing required fields: {", ".join(missing)}'}, status=400)
        if User.objects.filter(user_name=data['user_name']).exists():
            return JsonResponse({'error': 'that username is already taken'}, status=409)
        try:
            user = User.objects.create(
                user_email=data['user_email'],
                user_name=data['user_name'],
            )
        except IntegrityError:
            return JsonResponse({'error': 'a user with that email or username already exists'}, status=409)
        auto_join_houses(user)
        return JsonResponse(serialize_user(user))
@method_decorator(csrf_exempt, name='dispatch')
class UsernamesView(View):
    # usernames starting with the search text (any case), for finding people to invite.
    # only names are returned, not emails
    def get(self, request):
        search = request.GET.get('search', '').strip()
        if not search:
            return JsonResponse({'usernames': []})
        names = (User.objects.filter(user_name__istartswith=search)
                 .order_by(Lower('user_name'))
                 .values_list('user_name', flat=True)[:USERNAME_SEARCH_LIMIT])
        return JsonResponse({'usernames': list(names)})
@method_decorator(csrf_exempt, name='dispatch')
class UserView(View):
    # look up a user by email
    def get(self, request, user_email):
        user = get_object_or_404(User, user_email=user_email)
        auto_join_houses(user)
        return JsonResponse(serialize_user(user))

    # delete a user by email
    def delete(self, request, user_email):
        user = get_object_or_404(User, user_email=user_email)
        user.delete()
        return JsonResponse({'deleted': user_email})
@method_decorator(csrf_exempt, name='dispatch')
class UserHousesView(View):
    # list the houses a user is a regular user of
    def get(self, request, user_email):
        user = get_object_or_404(User, user_email=user_email)
        return JsonResponse({'houses': [serialize_house(house) for house in user.houses.all()]})
@method_decorator(csrf_exempt, name='dispatch')
class UserAdministeredHousesView(View):
    # list the houses a user is an admin of
    def get(self, request, user_email):
        user = get_object_or_404(User, user_email=user_email)
        return JsonResponse({'houses': [serialize_house(house) for house in user.administered_houses.all()]})
@method_decorator(csrf_exempt, name='dispatch')
class HousesView(View):
    # list every house
    def get(self, request):
        houses = House.objects.all()
        return JsonResponse({'houses': [serialize_house(house) for house in houses]})

    # create a house, adding the given user as its first user and admin
    def post(self, request):
        data = json.loads(request.body)
        missing = missing_fields(data, HOUSE_REQUIRED_FIELDS)
        if missing:
            return JsonResponse({'error': f'missing required fields: {", ".join(missing)}'}, status=400)
        try:
            user = User.objects.get(user_email=data['user_email'])
        except User.DoesNotExist:
            return JsonResponse({'error': 'no user with that email exists'}, status=400)

        try:
            house = House.objects.create(house_name=data['house_name'])
        except IntegrityError:
            return JsonResponse({'error': 'that house name is already taken'}, status=409)
        house.house_users.add(user)
        house.house_admins.add(user)
        return JsonResponse(serialize_house(house))
@method_decorator(csrf_exempt, name='dispatch')
class HouseUsersView(View):
    # list the regular users of a house
    def get(self, request, house_id):
        house = get_object_or_404(House, id=house_id)
        return JsonResponse({'users': [serialize_user(user) for user in house.house_users.all()]})

    # invite a user to a house, found by either their username or email; they
    # stay pending until they accept
    def post(self, request, house_id):
        house = get_object_or_404(House, id=house_id)
        data = json.loads(request.body)
        if data.get('user_name'):
            user = User.objects.filter(user_name=data['user_name']).first()
            if not user:
                return JsonResponse({'error': 'no user with that username exists'}, status=400)
        elif data.get('user_email'):
            user = User.objects.filter(user_email=data['user_email']).first()
            if not user:
                return JsonResponse({'error': 'no user with that email exists'}, status=400)
        else:
            return JsonResponse({'error': 'missing required fields: user_name or user_email'}, status=400)
        if house.house_users.filter(id=user.id).exists():
            return JsonResponse({'error': f'{user.user_name} is already in this house'}, status=409)
        if house.house_pending.filter(id=user.id).exists():
            return JsonResponse({'error': f'{user.user_name} has already been invited'}, status=409)
        house.house_pending.add(user)
        return JsonResponse(serialize_house(house))
@method_decorator(csrf_exempt, name='dispatch')
class HouseUserView(View):
    # remove a user (and their admin rights) from a house; the last admin can't be removed
    def delete(self, request, house_id, user_email):
        house = get_object_or_404(House, id=house_id)
        user = get_object_or_404(house.house_users, user_email=user_email)
        if is_last_admin(house, user):
            return JsonResponse({'error': 'a house needs at least one admin'}, status=400)
        house.house_admins.remove(user)
        house.house_users.remove(user)
        return JsonResponse(serialize_house(house))
@method_decorator(csrf_exempt, name='dispatch')
class HouseAdminsView(View):
    # list the admins of a house
    def get(self, request, house_id):
        house = get_object_or_404(House, id=house_id)
        return JsonResponse({'users': [serialize_user(user) for user in house.house_admins.all()]})

    # make an existing member of a house an admin
    def post(self, request, house_id):
        house = get_object_or_404(House, id=house_id)
        data = json.loads(request.body)
        missing = missing_fields(data, ['user_email'])
        if missing:
            return JsonResponse({'error': f'missing required fields: {", ".join(missing)}'}, status=400)
        try:
            user = User.objects.get(user_email=data['user_email'])
        except User.DoesNotExist:
            return JsonResponse({'error': 'no user with that email exists'}, status=400)
        if not house.house_users.filter(id=user.id).exists():
            return JsonResponse({'error': 'only members of a house can be made admins'}, status=400)
        house.house_admins.add(user)
        return JsonResponse(serialize_house(house))
@method_decorator(csrf_exempt, name='dispatch')
class HouseAdminView(View):
    # take a user's admin rights away, leaving them in the house; the last admin can't be removed
    def delete(self, request, house_id, user_email):
        house = get_object_or_404(House, id=house_id)
        user = get_object_or_404(house.house_admins, user_email=user_email)
        if is_last_admin(house, user):
            return JsonResponse({'error': 'a house needs at least one admin'}, status=400)
        house.house_admins.remove(user)
        return JsonResponse(serialize_house(house))
@method_decorator(csrf_exempt, name='dispatch')
class UserPendingHousesView(View):
    # list the houses a user has been invited to but hasn't accepted yet
    def get(self, request, user_email):
        user = get_object_or_404(User, user_email=user_email)
        return JsonResponse({'houses': [serialize_house(house) for house in user.pending_houses.all()]})
@method_decorator(csrf_exempt, name='dispatch')
class HousePendingView(View):
    # list the users invited to a house who haven't accepted yet
    def get(self, request, house_id):
        house = get_object_or_404(House, id=house_id)
        return JsonResponse({'users': [serialize_user(user) for user in house.house_pending.all()]})
@method_decorator(csrf_exempt, name='dispatch')
class HousePendingUserView(View):
    # decline an invite (or cancel one, as an admin): the user is dropped from the house
    def delete(self, request, house_id, user_email):
        house = get_object_or_404(House, id=house_id)
        user = get_object_or_404(house.house_pending, user_email=user_email)
        house.house_pending.remove(user)
        return JsonResponse(serialize_house(house))
@method_decorator(csrf_exempt, name='dispatch')
class HousePendingAcceptView(View):
    # accept an invite: the user moves from pending to a member of the house
    def post(self, request, house_id, user_email):
        house = get_object_or_404(House, id=house_id)
        user = get_object_or_404(house.house_pending, user_email=user_email)
        house.house_pending.remove(user)
        house.house_users.add(user)
        return JsonResponse(serialize_house(house))
@method_decorator(csrf_exempt, name='dispatch')
class HouseView(View):
    # look up a house by id
    def get(self, request, house_id):
        house = get_object_or_404(House, id=house_id)
        return JsonResponse(serialize_house(house))

    # delete a house by id
    def delete(self, request, house_id):
        house = get_object_or_404(House, id=house_id)
        house.delete()
        return JsonResponse({'deleted': house_id})
