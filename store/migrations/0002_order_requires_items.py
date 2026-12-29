"""Enforce the ERD's 1..* order composition at transaction commit."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("store", "0001_initial")]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE FUNCTION store_check_order_has_items() RETURNS trigger
                LANGUAGE plpgsql AS $$
                DECLARE
                    parent_id bigint;
                BEGIN
                    IF TG_OP = 'INSERT' THEN
                        parent_id := NEW.id;
                    ELSE
                        parent_id := OLD.order_id;
                    END IF;

                    -- Serialize concurrent removals. A deleted order needs no lines.
                    PERFORM 1 FROM store_order WHERE id = parent_id FOR UPDATE;
                    IF FOUND AND NOT EXISTS (
                        SELECT 1 FROM store_orderitem WHERE order_id = parent_id
                    ) THEN
                        RAISE EXCEPTION 'An order requires at least one item'
                            USING ERRCODE = '23514', CONSTRAINT = 'order_requires_items';
                    END IF;
                    RETURN NULL;
                END;
                $$;

                CREATE CONSTRAINT TRIGGER order_requires_items
                AFTER INSERT ON store_order
                DEFERRABLE INITIALLY DEFERRED
                FOR EACH ROW EXECUTE FUNCTION store_check_order_has_items();

                CREATE CONSTRAINT TRIGGER order_must_keep_items
                AFTER DELETE OR UPDATE OF order_id ON store_orderitem
                DEFERRABLE INITIALLY DEFERRED
                FOR EACH ROW EXECUTE FUNCTION store_check_order_has_items();
            """,
            reverse_sql="""
                DROP TRIGGER order_must_keep_items ON store_orderitem;
                DROP TRIGGER order_requires_items ON store_order;
                DROP FUNCTION store_check_order_has_items();
            """,
        ),
    ]
