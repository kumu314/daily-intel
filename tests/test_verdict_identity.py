import contextlib
import io
import sqlite3
import unittest
from pathlib import Path

from ingest import ingest
from verify import mark, rows


class VerdictTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript((Path(__file__).resolve().parents[1]/"db/schema.sql").read_text(encoding="utf-8"))

    def cross(self,label,due):
        return {"from":"A","to":"B","logic":"example","judge":label,"falsify":{"text":"threshold","due":due}}

    def load(self,*xs):
        return ingest(self.db,{"date":"2027-01-01","analysis":{"cross":list(xs)}})

    def test_changed_order_fails_closed(self):
        late=self.cross("late","2027-02-01")
        self.load(late)
        stale=rows(self.db)[0][0]
        self.load(late,self.cross("early","2027-01-02"))
        for k in [f"id:{stale}","1","id:0","id:"+"9"*24]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                mark(self.db,k,"miss","")
        self.assertEqual([x[7] for x in rows(self.db)],["pending","pending"])
        current=rows(self.db)[1][0]
        with contextlib.redirect_stdout(io.StringIO()):
            mark(self.db,f"id:{current}","hit","ok")
        self.assertEqual([x[7] for x in rows(self.db)],["pending","hit"])

    def test_different_predictions_with_same_label_survive_reviewed_reimport(self):
        a,b=self.cross("first","2027-03-01"),self.cross("other","2027-03-01")
        self.load(a)
        key=rows(self.db)[0][0]
        with contextlib.redirect_stdout(io.StringIO()):
            mark(self.db,f"id:{key}","hit","checked")
        self.load(a,b,b)
        self.load(a,b)
        self.assertEqual([(r[4],r[7],r[8]) for r in rows(self.db)],[("first","hit","checked"),("other","pending",None)])
