"""Your key design: how one event becomes DynamoDB item(s), and the keys each route queries.

The three access patterns (BRIEF.md) must each be answered by a Query or a GetItem,
never a Scan:
  P1  every access to building B on UTC day D, oldest first
  P2  the latest N accesses of user U, newest first
  P3  one event by its event_id

Write your design here first (it becomes "Data model" in your README):
  TODO A1: table(s), partition key and sort key values for P1, P2 and P3
  Data Model: 
  Access pattern:       PK                                      SK                              Read
  P1: building access   building#{building_code}#{utc_date}     {access_time}#{event_id}        Query
  P2: user access       user#{user_identity}                    {access_time}#{event_id}        Query
  P3: event by id       event#{event_id}                        DETAIL                          GetItem
"""
FIELDS = ["event_id", "building_code", "building_door_id", "user_identity", "access_time", "result"]

def event_key(event_id):
    return {"pk": f"event#{event_id}", "sk": "DETAIL"}

def items_for(event):
    """TODO A2: the item(s) to write for one valid, normalised event.
    Writing the same event again must produce exactly the same keys (idempotent)."""
    fields = {f: event[f] for f in FIELDS}
    event_id = fields["event_id"]
    access_time = fields["access_time"]
    day = access_time[:10]
    time_key = f"{access_time}#{event_id}"
    return [
        {
            **fields, 
            "pk": f"BUILDING#{fields['building_code']}#{day}",
            "sk": time_key,
        }, 
        {
            **fields, 
            "pk": f"USER#{fields['user_identity']}",
            "sk": time_key,
        }, 
        {
            **fields, **event_key(event_id)
        }
    ]

def public(item):
    """The event as the API returns it: the six FIELDS only, without your key attributes."""
    return {f: item[f] for f in FIELDS if f in item}
