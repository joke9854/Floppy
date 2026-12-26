"""Model fields of the app."""

import json

from django.db import models
from django.db.models.fields.json import KeyTransform
from django.db.models.query_utils import DeferredAttribute


class UndecodedJSON(str):
    """A JSON column as the database returned it, not decoded yet."""

    __slots__ = ()


class _DecodeOnRead(DeferredAttribute):
    """Decode the column when the attribute is first read."""

    def __get__(self, instance, cls=None):
        value = super().__get__(instance, cls)
        if isinstance(value, UndecodedJSON):
            value = instance.__dict__[self.field.attname] = json.loads(
                value, cls=self.field.decoder
            )
        return value

    def __set__(self, instance, value):
        # Having a setter is what makes Python call __get__ for a loaded value.
        instance.__dict__[self.field.attname] = value


class LazyJSONField(models.JSONField):
    """A JSONField for a large column that few readers of the row need.

    A title's watch providers are around 146 KiB (every region TMDB knows).
    Each query that loads titles decoded them, for lists, releases, history
    and statistics that never look at them. Here the text is kept as it came
    and decoded at the first `item.watch_providers`.

    `values()` and `values_list()` have no attribute to decode on: they return
    the text. Ask them for one key (a KeyTransform), which comes decoded.
    """

    descriptor_class = _DecodeOnRead

    def deconstruct(self):
        """Stay a plain JSONField to migrations: the column is the same."""
        name, _path, args, kwargs = super().deconstruct()
        return name, "django.db.models.JSONField", args, kwargs

    def from_db_value(self, value, expression, connection):
        """Keep the whole column's text; decode a part of it at once."""
        if isinstance(value, str) and not isinstance(expression, KeyTransform):
            return UndecodedJSON(value)
        return super().from_db_value(value, expression, connection)
