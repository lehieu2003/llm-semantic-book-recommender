

import json
from app.api.dependencies import get_db_connection
from app.models.event import EventCreate
# create table public.event_store (
#   id uuid not null default gen_random_uuid (),
#   created_at timestamp with time zone not null default now(),
#   action text not null,
#   source text not null,
#   payload jsonb null,
#   constraint event_store_pkey primary key (id)
# ) TABLESPACE pg_default;


class EventService:
    def __init__(self):
        self.db_conn = get_db_connection()

    async def create_event(self, event: EventCreate):
        try:
            with self.db_conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO event_store (action, source, payload)
                    VALUES (%s, %s, %s::jsonb)
                    """,
                    (event.action, event.source, event.payload.model_dump_json())
                )
                self.db_conn.commit()
            return {"success": True, "message": "Event created successfully"}
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            self.db_conn.close()


def get_event_service():
    return EventService()
