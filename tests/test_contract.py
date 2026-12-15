"""Regole del contratto comune (references/marketing-contract.md) applicate da tutti i validatori."""
import unittest

from scripts import validate_commercial_plan as com
from scripts import validate_competitive as cmp_
from scripts import validate_market as mkt
from scripts import validate_positioning as pos
from scripts import validate_segmentation as seg
import test_validate_commercial_plan as tcom
import test_validate_competitive as tcmp
import test_validate_market as tmkt
import test_validate_positioning as tpos
import test_validate_segmentation as tseg

SAMPLES = (
    ("commercial", com.validate, tcom.sample),
    ("competitive", cmp_.validate, tcmp.sample),
    ("market", mkt.validate, tmkt.sample),
    ("positioning", pos.validate, tpos.sample),
    ("segmentation", seg.validate, tseg.sample),
)
COMPLETE = (
    ("commercial", com.validate, lambda: tcom.make_complete(tcom.sample())),
    ("positioning", pos.validate, lambda: tpos.make_complete(tpos.sample())),
    ("segmentation", seg.validate, lambda: tseg.make_complete(tseg.sample())),
)


class Contract(unittest.TestCase):
    def has(self, errs, fragment, name):
        self.assertTrue(any(fragment in e for e in errs), f"{name}: {fragment!r} non trovato in {errs}")

    def test_complete_samples_pass(self):
        for name, validate, make in COMPLETE:
            self.assertEqual(validate(make()), [], name)

    # Tema 10: le date non si deducono
    def test_as_of_null_when_message_not_dated(self):
        for name, validate, sample in SAMPLES:
            a = sample(); a["context"]["as_of"] = None
            self.assertEqual(validate(a), [], name)  # ammesso: esito non COMPLETO
        for name, validate, make in COMPLETE:
            a = make(); a["context"]["as_of"] = None
            self.has(validate(a), "context.as_of: null (messaggio non datato) incompatibile con esito COMPLETO", name)

    def test_as_of_is_a_full_date_or_null(self):
        for name, validate, sample in SAMPLES:
            for bad in ("2026-12", "oggi", ""):
                a = sample(); a["context"]["as_of"] = bad
                self.has(validate(a), "context.as_of: data ISO", name)

    def test_approval_without_date_recorded_but_not_complete(self):
        a = tcom.sample()
        tcom.get(a, "activities", "ACT-01").update(status="DECISIONE_APPROVATA", approved_by="utente", approved_on=None)
        self.assertEqual(com.validate(a), [])
        a = tcom.make_complete(tcom.sample()); tcom.get(a, "activities", "ACT-01")["approved_on"] = None
        self.has(com.validate(a), "approvazioni senza data (approved_on null): ACT-01", "commercial")
        a = tseg.make_complete(tseg.sample()); a["criteria"][0]["approved_on"] = None
        self.has(seg.validate(a), "approvazioni senza data", "segmentation")
        a = tpos.make_complete(tpos.sample()); tpos.get(a, "positioning_options", "POS-01")["approved_on"] = None
        self.has(pos.validate(a), "approvazioni senza data", "positioning")

    def test_approval_needs_approver_and_iso_date(self):
        a = tseg.sample(); a["criteria"][0]["approved_by"] = None
        self.has(seg.validate(a), "DECISIONE_APPROVATA richiede approved_by", "segmentation")
        a = tseg.sample(); a["criteria"][0]["approved_on"] = "marzo 2026"
        self.has(seg.validate(a), "approved_on: data ISO", "segmentation")
        a = tcmp.sample(); a["pending_decisions"][0].update(status="DECISIONE_APPROVATA", approved_by="utente", approved_on=None)
        self.assertEqual(cmp_.validate(a), [])

    # Campi non forniti: null con esito non COMPLETO (il validatore non esige un testo)
    def test_unprovided_scope_fields_null_if_not_complete(self):
        a = tmkt.sample()
        a["context"].update(subject=None, geography=None, category=None)
        self.assertEqual(mkt.validate(a), [])
        a["outcome"] = "COMPLETO"
        self.has(mkt.validate(a), "context.subject: null incompatibile con esito COMPLETO", "market")
        a = tmkt.sample(); a["context"]["unit"] = None
        for e in a["estimates"]:
            e["unit"] = None
        self.has(mkt.validate(a), "context.unit: richiesto quando una stima ha un valore", "market")
        a = tmkt.sample(); a["context"]["subject"] = "n.d."
        self.has(mkt.validate(a), "non un segnaposto", "market")

    # Tema 1: VERIFICATO solo con testo esaminato e datato (anche nel dimensionamento di mercato)
    def test_market_verified_needs_examined_text(self):
        a = tmkt.sample(); e = tmkt.est(a, "MKT-01"); e["status"] = "VERIFICATO"
        self.has(mkt.validate(a), "VERIFICATO richiede il testo della fonte esaminato", "market")
        e["source"]["examined"] = True
        self.assertEqual(mkt.validate(a), [])
        e["source"]["date"] = "2026-01"  # data mensile della fonte, come scritta
        self.assertEqual(mkt.validate(a), [])
        e["source"]["date"] = "2026"
        self.has(mkt.validate(a), "source.date", "market")


if __name__ == "__main__":
    unittest.main()
