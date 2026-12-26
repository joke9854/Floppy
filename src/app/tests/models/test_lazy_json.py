"""A title's watch providers are decoded only when something reads them."""

import pickle

from django.contrib.auth import get_user_model
from django.test import TestCase

from app.models import Item, MediaTypes, Movie, Sources
from app.models.fields import UndecodedJSON

PROVIDERS = {"IT": {"flatrate": [{"provider_name": "Netflix", "provider_id": 8}]}}


class LazyJSONFieldTests(TestCase):
    """`Item.watch_providers`, as every reader and writer uses it."""

    def setUp(self):
        self.pk = Item.objects.create(
            media_id="1",
            source=Sources.TMDB.value,
            media_type=MediaTypes.MOVIE.value,
            title="A Movie",
            watch_providers=PROVIDERS,
        ).pk

    def _raw(self, item):
        return isinstance(item.__dict__.get("watch_providers"), UndecodedJSON)

    def test_a_loaded_title_decodes_on_the_first_read(self):
        item = Item.objects.get(pk=self.pk)
        self.assertTrue(self._raw(item))
        self.assertEqual(item.watch_providers, PROVIDERS)
        self.assertFalse(self._raw(item))
        self.assertIs(item.watch_providers, item.watch_providers)

    def test_related_and_deferred_titles_read_the_same(self):
        deferred = Item.objects.defer("watch_providers").get(pk=self.pk)
        self.assertNotIn("watch_providers", deferred.__dict__)
        self.assertEqual(deferred.watch_providers, PROVIDERS)
        user = get_user_model().objects.create_user(username="lazy", password=None)
        Movie.objects.bulk_create([Movie(user=user, item_id=self.pk)])
        movie = Movie.objects.select_related("item").get()
        self.assertTrue(self._raw(movie.item))
        self.assertEqual(movie.item.watch_providers, PROVIDERS)

    def test_a_pickled_title_still_reads(self):
        item = pickle.loads(pickle.dumps(Item.objects.get(pk=self.pk)))
        self.assertEqual(item.watch_providers, PROVIDERS)

    def test_saving_keeps_or_changes_it(self):
        item = Item.objects.get(pk=self.pk)
        item.title = "Another"
        item.save()
        self.assertEqual(Item.objects.get(pk=self.pk).watch_providers, PROVIDERS)
        item.watch_providers = {}
        item.save(update_fields=["watch_providers"])
        self.assertEqual(Item.objects.get(pk=self.pk).watch_providers, {})
        self.assertTrue(Item.objects.filter(pk=self.pk, watch_providers={}).exists())

    def test_it_is_still_a_json_column_to_migrations(self):
        _name, path, _args, _kwargs = Item._meta.get_field("watch_providers").deconstruct()
        self.assertEqual(path, "django.db.models.JSONField")
