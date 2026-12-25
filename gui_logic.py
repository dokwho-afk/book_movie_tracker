from i18n import tr


def filter_and_sort_items(
    items,
    query="",
    genre="",
    year="",
    rating="",
    status="",
    sort_key="",
    is_book=True,
):
    q = (query or "").strip().lower()
    if q:
        items = [
            b for b in items
            if q in b.title.lower()
            or q in b.person.lower()
            or any(q in g.lower() for g in b.genre)
            or q in (b.plot or "").lower()
        ]
    if genre:
        items = [b for b in items if genre in b.genre]
    if year:
        try:
            y = int(year)
            items = [b for b in items if b.year == y]
        except ValueError:
            pass
    if rating:
        try:
            r = int(rating)
            items = [b for b in items if b.rating == r]
        except ValueError:
            pass
    if status:
        items = [b for b in items if b.status == status]

    person_up = "sort_author_up" if is_book else "sort_director_up"
    person_down = "sort_author_down" if is_book else "sort_director_down"
    key_map = {
        tr("sort_order_new"): (lambda b: b.order, True),
        tr("sort_order_old"): (lambda b: b.order, False),
        tr("sort_title_up"): (lambda b: b.title.lower(), False),
        tr("sort_title_down"): (lambda b: b.title.lower(), True),
        tr(person_up): (lambda b: b.person.lower(), False),
        tr(person_down): (lambda b: b.person.lower(), True),
        tr("sort_year_up"): (lambda b: (b.year == 0, b.year), False),
        tr("sort_year_down"): (lambda b: (b.year == 0, -b.year), False),
        tr("sort_rating_up"): (
            lambda b: (b.rating is None,
                       b.rating if b.rating is not None else 0),
            False
        ),
        tr("sort_rating_down"): (
            lambda b: (b.rating is None,
                       -(b.rating if b.rating is not None else 0)),
            False
        ),
    }
    if sort_key and sort_key in key_map:
        key, rev = key_map[sort_key]
        items = sorted(items, key=key, reverse=rev)
    return items


def total_pages(count, page_size):
    if count == 0:
        return 1
    return (count + page_size - 1) // page_size


def page_slice(items, page, page_size):
    total = total_pages(len(items), page_size)
    if page >= total:
        page = total - 1
    if page < 0:
        page = 0
    start = page * page_size
    return items[start:start + page_size], page, total