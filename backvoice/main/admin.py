from django.contrib import admin

from .models import (
    ImaginedSpeechFile,
    Org,
    OrganizationSolicitation,
    Project,
    SyncEventLog,
    TimelineFile,
    User,
)

admin.site.register(Org)
admin.site.register(User)
admin.site.register(OrganizationSolicitation)
admin.site.register(Project)
admin.site.register(ImaginedSpeechFile)
admin.site.register(TimelineFile)
admin.site.register(SyncEventLog)
