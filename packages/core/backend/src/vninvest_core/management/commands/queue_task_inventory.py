from __future__ import annotations

from django.core.management.base import BaseCommand

from vninvest_core.queue_task_inventory import inventory_as_json


class Command(BaseCommand):
    help = 'Print Celery task inventory (JSON) for queue routing audit.'

    def handle(self, *args, **options):
        self.stdout.write(inventory_as_json())
