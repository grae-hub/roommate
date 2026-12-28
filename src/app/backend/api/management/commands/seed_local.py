"""Fills an empty local database with made-up users and houses.

Runs after migrations: locally from .local/k3d/deploy-local.sh, and in dev from the helm
migrate job (backend.env.seedTestData). Only runs when SEED_TEST_DATA is on, which prod never
sets. Seed users all have @example.com emails; if any exist the seed has already run, so it
does nothing. Real users and houses are left alone, and their names are never reused.
"""
import random

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from api.models import House, User

FIRST_NAMES = [
    'alex', 'amara', 'ben', 'chloe', 'dan', 'eli', 'emma', 'finn', 'grace', 'hana',
    'isla', 'jack', 'jade', 'kai', 'leah', 'leo', 'liam', 'lucy', 'maya', 'mia',
    'nate', 'noah', 'olive', 'omar', 'priya', 'quinn', 'rafael', 'rose', 'ruby', 'sam',
    'sara', 'theo', 'tom', 'uma', 'vera', 'will', 'xander', 'yara', 'zac', 'zoe',
    'aisha', 'bella', 'caleb', 'diego', 'ella', 'felix', 'georgia', 'harry', 'ivy', 'jonah',
]
LAST_NAMES = [
    'adams', 'ahmed', 'baker', 'brown', 'chen', 'clark', 'davies', 'diaz', 'evans', 'fischer',
    'garcia', 'green', 'hall', 'harris', 'ito', 'jones', 'kaur', 'kelly', 'khan', 'kim',
    'lee', 'lopez', 'martin', 'mehta', 'miller', 'moore', 'nguyen', 'novak', 'obrien', 'park',
    'patel', 'reid', 'rossi', 'santos', 'scott', 'silva', 'singh', 'smith', 'taylor', 'tran',
    'walker', 'wang', 'white', 'wilson', 'wong', 'wood', 'wright', 'young', 'zhang', 'ziegler',
]
STREETS = [
    'maple', 'oak', 'elm', 'birch', 'cedar', 'willow', 'ash', 'pine', 'rowan', 'hazel',
    'river', 'harbour', 'beach', 'hill', 'park', 'garden', 'station', 'church', 'mill', 'bridge',
    'king', 'queen', 'george', 'victoria', 'albert', 'william', 'elizabeth', 'charlotte', 'grey', 'bay',
    'ocean', 'forest', 'meadow', 'valley', 'lake', 'spring', 'sunset', 'highland', 'orchard', 'wattle',
]
STREET_TYPES = ['street', 'road', 'avenue', 'lane', 'place', 'crescent', 'court', 'drive', 'terrace', 'way']

# how many people live in a house, and how likely each size is
HOUSE_SIZES = [2, 3, 4, 5, 6, 8, 12]
HOUSE_SIZE_WEIGHTS = [20, 25, 25, 15, 8, 5, 2]


SEED_EMAIL_DOMAIN = 'example.com'


def make_usernames(count, rng, existing):
    # "maya.chen", then "maya.chen2" and so on once the pairs run out; skips names real users have
    tries = {}
    names = []
    while len(names) < count:
        base = f'{rng.choice(FIRST_NAMES)}.{rng.choice(LAST_NAMES)}'
        tries[base] = tries.get(base, 0) + 1
        name = base if tries[base] == 1 else f'{base}{tries[base]}'
        if name not in existing:
            names.append(name)
    return names


def make_house_names(count, rng, existing):
    names = set()
    while len(names) < count:
        name = f'{rng.randint(1, 300)} {rng.choice(STREETS)} {rng.choice(STREET_TYPES)}'
        if name not in existing:
            names.add(name)
    return sorted(names, key=lambda _: rng.random())


class Command(BaseCommand):
    help = 'Fills an empty local database with made-up users and houses.'

    def add_arguments(self, parser):
        parser.add_argument('--users', type=int, default=10000)
        parser.add_argument('--houses', type=int, default=1000)
        parser.add_argument('--seed', type=int, default=42, help='random seed, so every run makes the same data')

    def handle(self, *args, **options):
        if not settings.SEED_TEST_DATA:
            raise CommandError('refusing to seed: SEED_TEST_DATA is off (it should only be on for local and dev)')
        if User.objects.filter(user_email__endswith=f'@{SEED_EMAIL_DOMAIN}').exists():
            self.stdout.write('seed data already exists, skipping')
            return

        rng = random.Random(options['seed'])
        with transaction.atomic():
            users = User.objects.bulk_create(
                [User(user_name=name, user_email=f'{name}@{SEED_EMAIL_DOMAIN}')
                 for name in make_usernames(options['users'], rng,
                                            set(User.objects.values_list('user_name', flat=True)))],
                batch_size=2000,
            )
            houses = House.objects.bulk_create(
                [House(house_name=name) for name in make_house_names(
                    options['houses'], rng, set(House.objects.values_list('house_name', flat=True)))],
                batch_size=2000,
            )

            members, admins, pending = [], [], []
            for house in houses:
                size = min(rng.choices(HOUSE_SIZES, HOUSE_SIZE_WEIGHTS)[0], len(users))
                # pick a few extra so some can be pending invites rather than members
                picked = rng.sample(users, min(size + 2, len(users)))
                residents, others = picked[:size], picked[size:]
                admin_count = 2 if size > 2 and rng.random() < 0.3 else 1

                members += [House.house_users.through(house_id=house.id, user_id=u.id) for u in residents]
                admins += [House.house_admins.through(house_id=house.id, user_id=u.id) for u in residents[:admin_count]]
                if rng.random() < 0.25:
                    pending += [House.house_pending.through(house_id=house.id, user_id=u.id)
                                for u in others[:rng.randint(1, 2)]]

            House.house_users.through.objects.bulk_create(members, batch_size=5000)
            House.house_admins.through.objects.bulk_create(admins, batch_size=5000)
            House.house_pending.through.objects.bulk_create(pending, batch_size=5000)

        self.stdout.write(self.style.SUCCESS(
            f'seeded {len(users)} users, {len(houses)} houses, '
            f'{len(members)} memberships, {len(admins)} admins, {len(pending)} pending invites'
        ))
