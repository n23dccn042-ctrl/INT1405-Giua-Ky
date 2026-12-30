import unittest

from bully_election import Cluster, call


class BullyElectionTests(unittest.TestCase):
    def test_five_separate_processes_keep_healthy_leader(self):
        with Cluster() as cluster:
            pids = {
                call(address, {"type": "STATUS"}, timeout=2)["pid"]
                for address in cluster.addresses.values()
            }
            self.assertEqual(len(pids), 5)
            cluster.run_for(2.5)  # Dài hơn mọi failure timeout.
            self.assertEqual(cluster.leader_views(), {n: 5 for n in range(1, 6)})
            self.assertNotIn("ELECTION", "\n".join(cluster.trace))

    def test_p5_crash_elects_p4_automatically(self):
        with Cluster() as cluster:
            cluster.run_for(0.3)
            cluster.crash(5)
            self.assertEqual(cluster.wait_for_leader(4), {1: 4, 2: 4, 3: 4, 4: 4})
            trace = "\n".join(cluster.trace)
        for expected in (
            "Timeout detected! P5 is silent. Initiating Election...",
            "[P4] Send ELECTION -> P5",
            "[P4] Timeout waiting for P5",
            "[P4] No higher process replied -> NEW LEADER!",
            "[P4] Broadcast COORDINATOR victory to P1, P2, P3",
        ):
            self.assertIn(expected, trace)
        self.assertRegex(trace, r"\[P4\] Recv ELECTION <- P\d; reply OK")

    def test_two_crashes_then_recovered_p5_takes_over(self):
        with Cluster() as cluster:
            cluster.run_for(0.3)
            cluster.crash(5)
            cluster.crash(4)
            self.assertEqual(cluster.wait_for_leader(3), {1: 3, 2: 3, 3: 3})
            cluster.restart(5)
            self.assertEqual(cluster.wait_for_leader(5), {1: 5, 2: 5, 3: 5, 5: 5})

    def test_lone_survivor_becomes_leader(self):
        with Cluster() as cluster:
            for node in (5, 4, 3, 2):
                cluster.crash(node)
            self.assertEqual(cluster.wait_for_leader(1), {1: 1})

    def test_malformed_message_does_not_stop_node(self):
        with Cluster() as cluster:
            self.assertIsNone(call(cluster.addresses[1], ["not", "an", "object"], timeout=2))
            self.assertIsNotNone(call(cluster.addresses[1], {"type": "STATUS"}, timeout=2))


if __name__ == "__main__":
    unittest.main()
