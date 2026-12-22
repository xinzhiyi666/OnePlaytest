import unittest

from first_ride import held_still, route
from triggers import HOME, SITES, coverage, edge_ok, inventory, probes


class TriggerTests(unittest.TestCase):
    def setUp(self):
        self.sites = {k: dict(id=k, active=True, center=dict(x=0, z=0), size=dict(x=2, z=2))
                      for k in SITES}

    def test_inventory_drift(self):
        sites = list(self.sites.values())
        self.assertEqual([], inventory(sites))
        sites[1]['active'] = False
        faults = inventory(sites[1:] + [sites[2], dict(id='New', active=True)])
        self.assertEqual({'inactive', 'missing', 'duplicate', 'unmapped'},
                         {f.split(':')[0] for f in faults})

    def test_pickup_detects_motion_even_if_it_returns_to_start(self):
        points = [dict(riding=True, echoDocked=False, x=52.2, z=404.3) for _ in range(13)]
        rows = [dict(riding=True, state='TravelToBeach', motion=points)]
        self.assertTrue(held_still(rows))
        points[4]['x'] += .1
        self.assertFalse(held_still(rows))
        self.assertFalse(held_still([]))

    def test_pickup_routes_start_from_real_exit(self):
        for dismount in (False, True):
            steps = route(dismount)['steps']
            self.assertFalse(any(s['op'] in ('checkpoint', 'load') for s in steps))
            pickup = next(s for s in steps if s.get('arg') == 'EchoJoined')
            self.assertEqual(pickup['expect']['echoFollowing'], dismount)
            self.assertEqual(pickup['expect']['echoDocked'], not dismount)

    def test_all_sites_probed(self):
        case, spans = probes(self.sites)
        for site, (point, _) in SITES.items():
            a, b = spans[site, 'wrongState']
            self.assertEqual(5, b-a)
            self.assertEqual(point, tuple(case['steps'][a+1][axis] for axis in 'xyz'))
            self.assertEqual(site in HOME, (site, 'floorReentry') in spans)

    def test_no_effect_without_contact(self):
        site = 'SpiritConsoleTrigger'
        row = dict(touched=[site], transitions=['CheckSecurityTerminal'], doorOpen=False)
        self.assertTrue(coverage([row], [], [], {})[site]['normal']['passed'])
        row['touched'] = []
        self.assertFalse(coverage([row], [], [], {})[site]['normal']['passed'])

    def test_silence_does_not_prove_reentry(self):
        site = 'HomeArrivalTrigger'
        rows = [dict(transitions=[], prompt='', dialogue=False, riding=False, codePanel=False,
                     entered=[site] if i%2 else [], exited=[] if i%2 else [site]) for i in range(5)]
        self.assertTrue(edge_ok(site, 'wrongState', rows))
        rows[3]['entered'] = []
        self.assertFalse(edge_ok(site, 'wrongState', rows))
        rows[3]['entered'] = [site]
        rows[3]['transitions'] = ['ReturnHome']
        self.assertFalse(edge_ok(site, 'wrongState', rows))
