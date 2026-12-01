from datetime import timedelta

from sqlalchemy import select
from test_fetch_helpers import ctx, png_bytes  # noqa: F401

from app.models import ExpiredGuid, Feed, Item, ItemState, ItemTag, Subscription, Tag, User, utcnow
from app.services import images
from app.services.expiry import expire_items
from app.settings import update_system_settings


def setup(s, retention=30, min_items=0, expire_unread=True):
    update_system_settings(s, {"retention_days": retention, "min_items_per_feed": min_items,
                               "expire_unread": expire_unread})
    s.flush()


def make_feed(s, url="https://e.example/rss", retention=None, ages=(1, 10, 40, 50, 60)):
    f = Feed(url=url, title="E", retention_days=retention)
    s.add(f)
    s.flush()
    now = utcnow()
    items = []
    for i, age in enumerate(ages):
        it = Item(feed_id=f.id, guid=f"{url}#{i}", title=f"i{i}", published_at=now - timedelta(days=age))
        s.add(it)
        items.append(it)
    s.flush()
    return f, items


def guids(s, f):
    return sorted(s.execute(select(Item.guid).where(Item.feed_id == f.id)).scalars())


def test_basic_expiry_and_tombstones(ctx):
    setup(ctx)
    f, items = make_feed(ctx)
    tag = Tag(name="x")
    ctx.add(tag)
    ctx.flush()
    ctx.add(ItemTag(item_id=items[3].id, tag_id=tag.id, source="feed"))
    ctx.flush()
    assert expire_items(ctx) == 3
    ctx.commit()
    assert guids(ctx, f) == [f.url + "#0", f.url + "#1"]
    tombs = sorted(ctx.execute(select(ExpiredGuid.guid).where(ExpiredGuid.feed_id == f.id)).scalars())
    assert tombs == [f.url + "#2", f.url + "#3", f.url + "#4"]
    assert ctx.query(ItemTag).count() == 0
    assert expire_items(ctx) == 0  # idempotent


def test_retention_zero_never(ctx):
    setup(ctx, retention=0)
    f, _ = make_feed(ctx)
    assert expire_items(ctx) == 0
    setup(ctx, retention=30)
    f.retention_days = 0  # per-feed override: never
    ctx.flush()
    assert expire_items(ctx) == 0


def test_per_feed_retention_override(ctx):
    setup(ctx, retention=30)
    f, _ = make_feed(ctx, retention=5)
    g, _ = make_feed(ctx, url="https://g.example/rss", retention=55)
    assert expire_items(ctx) == 4 + 1
    assert guids(ctx, f) == [f.url + "#0"]
    assert guids(ctx, g) == [g.url + "#0", g.url + "#1", g.url + "#2", g.url + "#3"]


def test_starred_and_in_progress_kept(ctx):
    setup(ctx)
    u = ctx.query(User).first()
    f, items = make_feed(ctx)
    ctx.add(ItemState(user_id=u.id, item_id=items[2].id, starred=True, read=True))
    ctx.add(ItemState(user_id=u.id, item_id=items[3].id, playback_position=120.0, playback_completed=False))
    ctx.add(ItemState(user_id=u.id, item_id=items[4].id, playback_position=900.0, playback_completed=True, read=True))
    ctx.flush()
    assert expire_items(ctx) == 1
    assert guids(ctx, f) == [f.url + "#0", f.url + "#1", f.url + "#2", f.url + "#3"]
    assert ctx.query(ItemState).count() == 2  # state of deleted item removed


def test_min_items_per_feed(ctx):
    setup(ctx, retention=30, min_items=4)
    f, _ = make_feed(ctx)
    assert expire_items(ctx) == 1
    assert f.url + "#4" not in guids(ctx, f)
    setup(ctx, retention=30, min_items=10)
    g, _ = make_feed(ctx, url="https://g.example/rss", ages=(100, 200, 300))
    assert expire_items(ctx) == 0


def test_expire_unread_false(ctx):
    setup(ctx, expire_unread=False)
    u1 = ctx.query(User).first()
    u2 = User(name="Other")
    ctx.add(u2)
    ctx.flush()
    f, items = make_feed(ctx)
    ctx.add_all([Subscription(user_id=u1.id, feed_id=f.id), Subscription(user_id=u2.id, feed_id=f.id)])
    # item2: read by both -> expirable; item3: read by u1 only -> kept; item4: unread -> kept
    ctx.add_all([
        ItemState(user_id=u1.id, item_id=items[2].id, read=True),
        ItemState(user_id=u2.id, item_id=items[2].id, read=True),
        ItemState(user_id=u1.id, item_id=items[3].id, read=True),
    ])
    ctx.flush()
    assert expire_items(ctx) == 1
    assert f.url + "#2" not in guids(ctx, f)
    assert len(guids(ctx, f)) == 4
    # with expire_unread True the unread ones go too
    setup(ctx, expire_unread=True)
    assert expire_items(ctx) == 2


def test_feed_without_subscribers_expire_unread_false(ctx):
    setup(ctx, expire_unread=False)
    f, _ = make_feed(ctx)
    assert expire_items(ctx) == 3  # nobody can read them; nothing to protect


def test_cached_images_deleted_unless_shared(app, ctx):
    setup(ctx)
    f, items = make_feed(ctx)
    root = images.media_dir()
    for rel in ("items/aa/old.webp", "items/bb/shared.webp"):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(b"x")
    items[2].image_path = "items/aa/old.webp"
    items[3].image_path = "items/bb/shared.webp"
    items[0].image_path = "items/bb/shared.webp"  # fresh item shares the file
    ctx.flush()
    assert expire_items(ctx) == 3
    assert not (root / "items/aa/old.webp").exists()
    assert (root / "items/bb/shared.webp").exists()
