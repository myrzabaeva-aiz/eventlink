"""Static contracts only (no fake claims of PostgreSQL/API execution)."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StaticContract(unittest.TestCase):
    def test_backend_syntax_and_routes(self):
        source = (ROOT / 'backend/app.py').read_text()
        tree = ast.parse(source)
        names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        for name in ('signup', 'signin', 'create_event', 'register_event',
                     'book_event_ticket', 'request_contact', 'send_message',
                     'mark_attendance', 'review_event', 'organizer_reports'):
            self.assertIn(name, names)

    def test_existing_schema_has_11_tables(self):
        schema = (ROOT / 'database/schema.sql').read_text()
        self.assertEqual(len(re.findall(r'CREATE TABLE eventlink\.', schema)), 11)
        self.assertIn('uq_user_event_registration UNIQUE (user_id, event_id)', schema)
        self.assertIn('registration_id BIGINT NOT NULL UNIQUE', schema)

    def test_booking_calls_existing_sql_function(self):
        source = (ROOT / 'backend/app.py').read_text()
        tx = (ROOT / 'database/transactions.sql').read_text()
        for fn in ('register_for_event', 'book_ticket', 'cancel_registration'):
            self.assertIn('eventlink.' + fn + '(%s,%s)', source)
            self.assertIn('FUNCTION eventlink.' + fn + '(', tx)
        self.assertIn('FOR UPDATE', tx)

    def test_new_sources_compile(self):
        for filename in ('backend/app.py', 'scripts/test_step03.py'):
            compile((ROOT / filename).read_text(), filename, 'exec')


if __name__ == '__main__':
    unittest.main()
