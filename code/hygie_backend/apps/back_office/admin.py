"""
Fiches fournies par Django et par simplejwt, réenregistrées avec le thème Unfold pour que tout
le back-office ait le même habillage. Leur comportement ne change pas.
"""
from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as GroupAdminDjango
from django.contrib.auth.models import Group
from rest_framework_simplejwt.token_blacklist.admin import (
    BlacklistedTokenAdmin as BlacklistedTokenAdminJwt,
    OutstandingTokenAdmin as OutstandingTokenAdminJwt,
)
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from unfold.admin import ModelAdmin

for modele in (Group, OutstandingToken, BlacklistedToken):
    if admin.site.is_registered(modele):
        admin.site.unregister(modele)


@admin.register(Group)
class GroupAdmin(GroupAdminDjango, ModelAdmin):
    pass


@admin.register(OutstandingToken)
class OutstandingTokenAdmin(OutstandingTokenAdminJwt, ModelAdmin):
    pass


@admin.register(BlacklistedToken)
class BlacklistedTokenAdmin(BlacklistedTokenAdminJwt, ModelAdmin):
    pass
