from django.db import transaction
import threading
from .tasks import *

def fire_task_async(employer_id, candidate_id):
    notify_candidate_profile_view.apply_async(
        args=(employer_id, candidate_id),
        ignore_result=True
    )

def create_or_get_objects(model, data_list, name_field):
    """
    Optimized helper to fetch/create skills or tags in batch.
    Handles cases:
        - {'id': 1}
        - {'name': 'Python'}
        - {'id': 5, 'name': 'Python'}
    """
    ids = [int(item['id']) for item in data_list if item.get('id')]
    names = [item['name'].strip().title() for item in data_list if item.get('name')]

    

    # Fetch existing by ids & names in one go
    existing_by_id = {obj.id: obj for obj in model.objects.filter(id__in=ids)}
    existing_by_name = {getattr(obj, name_field).title(): obj for obj in model.objects.filter(**{f"{name_field}__in": names})}

    result_objs = []

    with transaction.atomic():
        for item in data_list:
            obj = None
            item_id = int(item.get('id')) if item.get('id') else None
            item_name = item.get('name')
            normalized_name = item_name.strip().title() if item_name else None

            if item_id:  # Case 1 & 3
                obj = existing_by_id.get(item_id)
                if not obj:
                    raise Exception(f"{model.__name__} with ID {item_id} does not exist")
                
                # If name is also provided, validate consistency
                if normalized_name and getattr(obj, name_field).title() != normalized_name:
                    raise Exception(
                        f"Mismatch: ID {item_id} belongs to '{getattr(obj, name_field)}' not '{normalized_name}'"
                    )

            elif normalized_name:  # Case 2
                obj = existing_by_name.get(normalized_name)
                if not obj:
                    obj = model.objects.create(**{name_field: normalized_name})
                    existing_by_name[normalized_name] = obj
            else:
                raise Exception(f"Invalid entry in {model.__name__}: {item}")

            result_objs.append(obj)

        return result_objs



