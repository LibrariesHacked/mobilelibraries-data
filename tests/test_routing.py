import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from scripts import routing
from scripts import validate
from scripts import audit_plausibility
from scripts.combine import count_partial_route_groups


class OsrmRouteTests(unittest.TestCase):
    def test_leg_boundaries_follow_step_geometry(self):
        response = {
            "code": "Ok",
            "routes": [{
                "geometry": {"type": "LineString", "coordinates": [[0, 0], [1, 0], [2, 0], [3, 0]]},
                "legs": [
                    {"distance": 1, "duration": 2, "steps": [
                        {"geometry": {"coordinates": [[0, 0], [1, 0], [1.01, 0]]}},
                        {"geometry": {"coordinates": [[1.01, 0], [1.01, 0]]}},
                    ]},
                    {"distance": 3, "duration": 4, "steps": [
                        {"geometry": {"coordinates": [[1.01, 0], [2, 0], [3, 0]]}},
                    ]},
                ],
                "distance": 4,
                "duration": 6,
            }],
        }
        with patch.object(routing.requests, "get", return_value=SimpleNamespace(status_code=200, json=lambda: response, raise_for_status=lambda: None)):
            result = routing.route_osrm([[0, 0], [1.01, 0], [3, 0]])

        feature = result["features"][0]
        geometry = feature["geometry"]["coordinates"]
        waypoints = feature["properties"]["way_points"]
        self.assertEqual([[0, 0], [1.01, 0], [3, 0]], [geometry[index] for index in waypoints])
        self.assertEqual([1, 3], [segment["distance"] for segment in feature["properties"]["segments"]])

    def test_missing_step_geometry_is_rejected(self):
        response = {"code": "Ok", "routes": [{"legs": [{"steps": []}]}]}
        with patch.object(routing.requests, "get", return_value=SimpleNamespace(status_code=200, json=lambda: response, raise_for_status=lambda: None)):
            with self.assertRaisesRegex(ValueError, "without step geometry"):
                routing.route_osrm([[0, 0], [1, 0]])

    def test_disconnected_steps_are_rejected(self):
        response = {"code": "Ok", "routes": [{"legs": [{"steps": [
            {"geometry": {"coordinates": [[0, 0], [1, 0]]}},
            {"geometry": {"coordinates": [[2, 0], [3, 0]]}},
        ]}]}]}
        with patch.object(routing.requests, "get", return_value=SimpleNamespace(json=lambda: response, raise_for_status=lambda: None)):
            with self.assertRaisesRegex(ValueError, "disconnected"):
                routing.route_osrm([[0, 0], [3, 0]])

    def test_small_snap_difference_between_legs_is_retained(self):
        response = {"code": "Ok", "routes": [{
            "distance": 2, "duration": 2, "legs": [
                {"distance": 1, "duration": 1, "steps": [
                    {"geometry": {"coordinates": [[0, 0], [1, 0]]}},
                ]},
                {"distance": 1, "duration": 1, "steps": [
                    {"geometry": {"coordinates": [[1.00001, 0], [2, 0]]}},
                ]},
            ],
        }]}
        with patch.object(routing.requests, "get", return_value=SimpleNamespace(json=lambda: response, raise_for_status=lambda: None)):
            feature = routing.route_osrm([[0, 0], [1, 0], [2, 0]])["features"][0]
        self.assertIn([1.00001, 0], feature["geometry"]["coordinates"])
        self.assertEqual([0, 1, 3], feature["properties"]["way_points"])


class GenerateRoutesTests(unittest.TestCase):
    def test_private_gaps_split_route_without_reusing_whole_route_geometry(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "data"
            routes_dir = data_dir / "routes"
            official_dir = routes_dir / "official"
            official_dir.mkdir(parents=True)
            header = "mobile_name,route,stop,type,geox,geoy,arrival,departure,day,frequency,start\n"
            rows = [
                "Bus,A,First,Public,-2,56,09:00,09:10,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05",
                "Bus,A,School,Private,-2.01,56,09:20,09:30,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05",
                "Bus,A,Visit,Private,,,09:40,09:50,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05",
                "Bus,A,Third,Public,-2.02,56,10:00,10:10,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05",
                "Bus,A,Fourth,Public,-2.03,56,10:20,10:30,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05",
            ]
            stop_file = data_dir / "sample.csv"
            stop_file.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
            official = {"type": "FeatureCollection", "features": [{
                "type": "Feature", "properties": {"mobile": "Bus", "route": "A"},
                "geometry": {"type": "LineString", "coordinates": [[-2, 56], [-2.03, 56]]},
            }]}
            (official_dir / "sample_official_routes.geojson").write_text(json.dumps(official), encoding="utf-8")
            (routes_dir / "sample_routes.geojson").write_text(json.dumps(official), encoding="utf-8")
            (routes_dir / "sample_routes.csv").write_text("mobile,route\nBus,A\n", encoding="utf-8")

            def response(coords, **kwargs):
                return {"features": [{
                    "type": "Feature", "geometry": {"type": "LineString", "coordinates": coords},
                    "properties": {"source": "osrm", "way_points": [0, 1],
                                   "segments": [{"distance": 100, "duration": 30}]},
                }]}

            with (patch.object(routing, "DATA_DIR", data_dir),
                  patch.object(routing, "ROUTES_DIR", routes_dir),
                  patch.object(routing, "OFFICIAL_ROUTES_DIR", official_dir),
                  patch.object(routing, "route_osrm", side_effect=response) as engine,
                  patch.object(routing.time, "sleep")):
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                self.assertEqual([[[-2, 56], [-2.01, 56]], [[-2.02, 56], [-2.03, 56]]],
                                 [call.args[0] for call in engine.call_args_list])
                with (routes_dir / "sample_routes.csv").open(encoding="utf-8", newline="") as file:
                    trips = list(csv.DictReader(file))
                features = json.loads((routes_dir / "sample_routes.geojson").read_text(encoding="utf-8"))["features"]
                self.assertEqual([("First", "School"), ("Third", "Fourth")],
                                 [(t["origin_stop"], t["destination_stop"]) for t in trips])
                self.assertEqual([("partial", 1), ("partial", 2)],
                                 [(f["properties"]["route_status"], f["properties"]["section"]) for f in features])
                self.assertEqual([], routing.verify_routes_for_authority("sample"))

                route_csv = routes_dir / "sample_routes.csv"
                original_trips = route_csv.read_text(encoding="utf-8")
                route_csv.write_text(original_trips.replace("Third", "First"), encoding="utf-8")
                self.assertTrue(any("stop order" in issue for issue in routing.verify_routes_for_authority("sample")))
                route_csv.write_text(original_trips, encoding="utf-8")
                geojson_path = routes_dir / "sample_routes.geojson"
                original_features = geojson_path.read_text(encoding="utf-8")
                features[0]["properties"]["route_status"] = "complete"
                geojson_path.write_text(json.dumps({"features": features}), encoding="utf-8")
                self.assertTrue(any("partial route sections" in issue for issue in routing.verify_routes_for_authority("sample")))
                geojson_path.write_text(json.dumps({"features": features[:1]}), encoding="utf-8")
                self.assertTrue(any("route geometry" in issue for issue in routing.verify_routes_for_authority("sample")))
                geojson_path.write_text(original_features, encoding="utf-8")

                # The entire timetable must be sound, including the private visit.
                stop_file.write_text(header + "\n".join(rows).replace("09:40,09:50", "09:25,09:50") + "\n",
                                     encoding="utf-8")
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                self.assertEqual(2, engine.call_count)
                self.assertEqual([], routing.verify_routes_for_authority("sample"))
                self.assertIn("overlap", (routes_dir / "sample_route_omissions.csv").read_text(encoding="utf-8"))

                # Public gaps do not gain the private-visit exception.
                stop_file.write_text(header + "\n".join(rows).replace("Visit,Private", "Visit,Public") + "\n",
                                     encoding="utf-8")
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                self.assertEqual(2, engine.call_count)

                # A failure in one section omits the entire group, including earlier results.
                stop_file.write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
                engine.side_effect = [response([[-2, 56], [-2.01, 56]]), None]
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                self.assertEqual([], json.loads((routes_dir / "sample_routes.geojson").read_text(encoding="utf-8"))["features"])
                with (routes_dir / "sample_routes.csv").open(encoding="utf-8", newline="") as file:
                    self.assertEqual([], list(csv.DictReader(file)))

    def test_group_with_only_isolated_public_stops_is_omitted(self):
        stops = [
            {"mobile_name": "Bus", "route": "A", "stop": name, "type": kind, "geox": x, "geoy": y,
             "arrival": arrival, "departure": departure, "day": "Monday",
             "frequency": "FREQ=WEEKLY;INTERVAL=1", "start": "2026-01-05"}
            for name, kind, x, y, arrival, departure in [
                ("Visit", "Private", "", "", "09:00", "09:10"),
                ("Only", "Public", "-2", "56", "09:20", "09:30"),
                ("Visit 2", "Private", "", "", "09:40", "09:50"),
            ]
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "data"
            data_dir.mkdir()
            with (data_dir / "sample.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=stops[0].keys())
                writer.writeheader()
                writer.writerows(stops)
            with (patch.object(routing, "DATA_DIR", data_dir),
                  patch.object(routing, "ROUTES_DIR", data_dir / "routes"),
                  patch.object(routing, "OFFICIAL_ROUTES_DIR", data_dir / "routes" / "official"),
                  patch.object(routing, "route_osrm") as engine):
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
            engine.assert_not_called()
            self.assertIn("no coordinates", (data_dir / "routes" / "sample_route_omissions.csv").read_text(encoding="utf-8"))

    def test_ambiguous_routes_are_omitted_and_reported(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "data"
            routes_dir = data_dir / "routes"
            data_dir.mkdir()
            (data_dir / "sample.csv").write_text(
                "mobile_name,route,stop,geox,geoy,arrival,departure,day,frequency,start\n"
                "Bus,A,First,-2,56,09:00,10:00,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n"
                "Bus,A,Second,-2.1,56.1,09:30,10:30,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n",
                encoding="utf-8",
            )
            with (
                patch.object(routing, "DATA_DIR", data_dir),
                patch.object(routing, "ROUTES_DIR", routes_dir),
                patch.object(routing, "OFFICIAL_ROUTES_DIR", routes_dir / "official"),
                patch.object(routing, "route_osrm") as route_osrm,
            ):
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
            route_osrm.assert_not_called()
            with (routes_dir / "sample_routes.csv").open(encoding="utf-8", newline="") as file:
                self.assertEqual([], list(csv.DictReader(file)))
            with (routes_dir / "sample_route_omissions.csv").open(encoding="utf-8", newline="") as file:
                omissions = list(csv.DictReader(file))
            self.assertEqual("A", omissions[0]["route"])
            self.assertIn("overlap", omissions[0]["reason"])

    def test_route_group_checks_days_phases_and_missing_locations(self):
        first = {
            "mobile_name": "Bus", "route": "A", "day": "Monday", "frequency": "FREQ=WEEKLY;INTERVAL=2",
            "start": "2026-01-05", "arrival": "09:00", "departure": "09:30", "geox": "-2", "geoy": "56",
        }
        second = {**first, "arrival": "10:00", "departure": "10:30"}
        self.assertEqual("", routing.route_omission_reason("sample", [first, second]))
        self.assertIn("weekday", routing.route_omission_reason("sample", [first, {**second, "day": "Tuesday"}]))
        self.assertIn("phases", routing.route_omission_reason("sample", [first, {**second, "start": "2026-01-12"}]))
        self.assertIn("coordinates", routing.route_omission_reason("sample", [first, {**second, "geox": ""}]))
        self.assertIn("coordinates", routing.route_omission_reason("sample", [first, {**second, "geoy": "91"}]))
        self.assertIn("overlap", routing.route_omission_reason(
            "sample", [first, {**second, "arrival": "09:30", "geox": "-2.1"}]
        ))
        east = [{**s, "mobile_name": "East Riding Mobile Library"} for s in (first, second)]
        self.assertIn("synthetic", routing.route_omission_reason("east_riding_of_yorkshire", east))

    def test_route_with_distant_road_snap_is_omitted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "data"
            routes_dir = data_dir / "routes"
            data_dir.mkdir()
            (data_dir / "sample.csv").write_text(
                "mobile_name,route,stop,geox,geoy,arrival,departure,day,frequency,start\n"
                "Bus,A,First,-2,56,09:00,09:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n"
                "Bus,A,Second,-2.1,56.1,10:00,10:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n",
                encoding="utf-8",
            )
            response = {"features": [{
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-2.0, 56.0], [-3.0, 56.1]]},
                "properties": {"way_points": [0, 1], "segments": [{"distance": 1, "duration": 1}]},
            }]}
            with (
                patch.object(routing, "DATA_DIR", data_dir),
                patch.object(routing, "ROUTES_DIR", routes_dir),
                patch.object(routing, "OFFICIAL_ROUTES_DIR", routes_dir / "official"),
                patch.object(routing, "route_osrm", return_value=response),
            ):
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
            with (routes_dir / "sample_route_omissions.csv").open(encoding="utf-8", newline="") as file:
                self.assertIn("1 km", list(csv.DictReader(file))[0]["reason"])

    def test_implausible_travel_time_is_omitted_including_cached_routes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "data"
            routes_dir = data_dir / "routes"
            data_dir.mkdir()
            stop_file = data_dir / "sample.csv"
            stop_file.write_text(
                "mobile_name,route,stop,geox,geoy,arrival,departure,day,frequency,start\n"
                "Bus,A,First,-2,56,09:00,09:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n"
                "Bus,A,Second,-2.1,56.1,10:00,10:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n",
                encoding="utf-8",
            )
            response = {"features": [{
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[-2, 56], [-2.1, 56.1]]},
                "properties": {"source": "osrm", "way_points": [0, 1],
                               "segments": [{"distance": 1000, "duration": 2400}]},
            }]}
            with (patch.object(routing, "DATA_DIR", data_dir),
                  patch.object(routing, "ROUTES_DIR", routes_dir),
                  patch.object(routing, "OFFICIAL_ROUTES_DIR", routes_dir / "official"),
                  patch.object(routing, "route_osrm", return_value=response) as route_osrm,
                  patch.object(routing.time, "sleep")):
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                stop_file.write_text(stop_file.read_text(encoding="utf-8").replace("10:00,10:15", "09:20,09:35"), encoding="utf-8")
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                self.assertEqual(1, route_osrm.call_count)
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                self.assertEqual(2, route_osrm.call_count)
            with (routes_dir / "sample_route_omissions.csv").open(encoding="utf-8", newline="") as file:
                self.assertIn("timetable allows 5.0 minutes", list(csv.DictReader(file))[0]["reason"])
            with (routes_dir / "sample_routes.csv").open(encoding="utf-8", newline="") as file:
                self.assertEqual([], list(csv.DictReader(file)))

    def test_travel_time_tolerates_estimates_and_includes_breaks(self):
        self.assertFalse(routing.travel_time_mismatch(15, 30.5))
        self.assertFalse(routing.travel_time_mismatch(60, 30.5))
        self.assertTrue(routing.travel_time_mismatch(15, 36))

    def test_unreliable_official_lines_are_omitted(self):
        geometries = [
            ({"type": "MultiLineString", "coordinates": [
                [[-2, 56], [-2.01, 56]], [[-2.09, 56.1], [-2.1, 56.1]],
            ]}, "disconnected"),
            ({"type": "LineString", "coordinates": [
                [-3, 56], [-3.01, 56], [-3.02, 56], [-3.03, 56], [-3.04, 56],
            ]}, "1 km"),
        ]
        for geometry, expected in geometries:
            with self.subTest(expected=expected), tempfile.TemporaryDirectory() as temp_dir:
                data_dir = Path(temp_dir) / "data"
                routes_dir = data_dir / "routes"
                official_dir = routes_dir / "official"
                official_dir.mkdir(parents=True)
                (data_dir / "sample.csv").write_text(
                    "mobile_name,route,stop,geox,geoy,arrival,departure,day,frequency,start\n"
                    "Bus,A,First,-2,56,09:00,09:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n"
                    "Bus,A,Second,-2.1,56.1,10:00,10:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n",
                    encoding="utf-8",
                )
                (official_dir / "sample_official_routes.geojson").write_text(json.dumps({
                    "type": "FeatureCollection", "features": [{
                        "type": "Feature", "properties": {"mobile": "Bus", "route": "A"},
                        "geometry": geometry,
                    }],
                }), encoding="utf-8")
                with (patch.object(routing, "DATA_DIR", data_dir),
                      patch.object(routing, "ROUTES_DIR", routes_dir),
                      patch.object(routing, "OFFICIAL_ROUTES_DIR", official_dir)):
                    self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                with (routes_dir / "sample_route_omissions.csv").open(encoding="utf-8", newline="") as file:
                    self.assertIn(expected, list(csv.DictReader(file))[0]["reason"])
                with (routes_dir / "sample_routes.csv").open(encoding="utf-8", newline="") as file:
                    self.assertEqual([], list(csv.DictReader(file)))

    def test_canonical_mobile_name_is_preserved_in_route_and_trip_output(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "data"
            routes_dir = data_dir / "routes"
            data_dir.mkdir()
            stop_file = data_dir / "sample.csv"
            with stop_file.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=["mobile_name", "route", "stop", "geox", "geoy", "arrival",
                                "departure", "day", "frequency", "start"],
                )
                writer.writeheader()
                writer.writerows([
                    {"mobile_name": "Book Bus", "route": "Route A", "stop": "First", "geox": "-2.0", "geoy": "56.0", "arrival": "09:00", "departure": "09:15", "day": "Monday", "frequency": "FREQ=WEEKLY;INTERVAL=1", "start": "2026-01-05"},
                    {"mobile_name": "Book Bus", "route": "Route A", "stop": "Second", "geox": "-2.1", "geoy": "56.1", "arrival": "10:00", "departure": "10:15", "day": "Monday", "frequency": "FREQ=WEEKLY;INTERVAL=1", "start": "2026-01-05"},
                ])

            route_response = {
                "features": [{
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": [[-2.0, 56.0], [-2.1, 56.1]]},
                    "properties": {"way_points": [0, 1], "segments": [{"distance": 100, "duration": 30}]},
                }]
            }
            with (
                patch.object(routing, "DATA_DIR", data_dir),
                patch.object(routing, "ROUTES_DIR", routes_dir),
                patch.object(routing, "OFFICIAL_ROUTES_DIR", routes_dir / "official"),
                patch.object(routing, "route_osrm", return_value=route_response),
                patch.object(routing.time, "sleep"),
            ):
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))

            with (routes_dir / "sample_routes.csv").open(encoding="utf-8", newline="") as file:
                trips = list(csv.DictReader(file))
            with (routes_dir / "sample_routes.geojson").open(encoding="utf-8") as file:
                features = json.load(file)["features"]

            self.assertEqual(["Book Bus"], [trip["mobile"] for trip in trips])
            self.assertEqual(["Book Bus"], [feature["properties"]["mobile"] for feature in features])

    def test_cached_route_updates_stop_names_without_rerouting(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "data"
            routes_dir = data_dir / "routes"
            data_dir.mkdir()
            stop_file = data_dir / "sample.csv"
            with stop_file.open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=["mobile_name", "route", "stop", "geox", "geoy", "arrival",
                                "departure", "day", "frequency", "start"],
                )
                writer.writeheader()
                writer.writerows([
                    {"mobile_name": "Book Bus", "route": "Route A", "stop": "First", "geox": "-2.0", "geoy": "56.0", "arrival": "09:00", "departure": "09:15", "day": "Monday", "frequency": "FREQ=WEEKLY;INTERVAL=1", "start": "2026-01-05"},
                    {"mobile_name": "Book Bus", "route": "Route A", "stop": "Second", "geox": "-2.1", "geoy": "56.1", "arrival": "10:00", "departure": "10:15", "day": "Monday", "frequency": "FREQ=WEEKLY;INTERVAL=1", "start": "2026-01-05"},
                ])

            response = {
                "features": [{
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": [[-2.0, 56.0], [-2.1, 56.1]]},
                    "properties": {"source": "osrm", "way_points": [0, 1], "segments": [{"distance": 100, "duration": 30}]},
                }]
            }
            with (
                patch.object(routing, "DATA_DIR", data_dir),
                patch.object(routing, "ROUTES_DIR", routes_dir),
                patch.object(routing, "OFFICIAL_ROUTES_DIR", routes_dir / "official"),
                patch.object(routing, "route_osrm", return_value=response) as route_osrm,
                patch.object(routing.time, "sleep"),
            ):
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                stop_file.write_text(
                    stop_file.read_text(encoding="utf-8").replace("First", "Renamed first").replace("Second", "Renamed second"),
                    encoding="utf-8",
                )
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                self.assertEqual(1, route_osrm.call_count)
                geojson_path = routes_dir / "sample_routes.geojson"
                old_geojson = json.loads(geojson_path.read_text(encoding="utf-8"))
                del old_geojson["features"][0]["properties"]["source"]
                geojson_path.write_text(json.dumps(old_geojson), encoding="utf-8")
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))

            self.assertEqual(2, route_osrm.call_count)
            with (routes_dir / "sample_routes.csv").open(encoding="utf-8", newline="") as file:
                trips = list(csv.DictReader(file))
            self.assertEqual("Renamed first", trips[0]["origin_stop"])
            self.assertEqual("Renamed second", trips[0]["destination_stop"])
            self.assertEqual("100", trips[0]["distance"])
            self.assertEqual([], validate.validate_route_trip_files(data_dir))

    def test_removed_route_is_dropped_and_failed_rerouting_preserves_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "data"
            routes_dir = data_dir / "routes"
            data_dir.mkdir()
            stop_file = data_dir / "sample.csv"
            header = "mobile_name,route,stop,geox,geoy,arrival,departure,day,frequency,start\n"
            route_a = ("Bus,A,First,-2,56,09:00,09:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n"
                       "Bus,A,Second,-2.1,56.1,10:00,10:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n")
            route_b = ("Bus,B,Third,-2,56,09:00,09:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n"
                       "Bus,B,Fourth,-2.1,56.1,10:00,10:15,Monday,FREQ=WEEKLY;INTERVAL=1,2026-01-05\n")
            stop_file.write_text(header + route_a + route_b, encoding="utf-8")
            response = {
                "features": [{
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": [[-2.0, 56.0], [-2.1, 56.1]]},
                    "properties": {"source": "osrm", "way_points": [0, 1], "segments": [{"distance": 100, "duration": 30}]},
                }]
            }
            with (
                patch.object(routing, "DATA_DIR", data_dir),
                patch.object(routing, "ROUTES_DIR", routes_dir),
                patch.object(routing, "OFFICIAL_ROUTES_DIR", routes_dir / "official"),
                patch.object(routing, "route_osrm", side_effect=lambda *args, **kwargs: json.loads(json.dumps(response))) as route_osrm,
                patch.object(routing.time, "sleep"),
            ):
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                stop_file.write_text(header + route_a, encoding="utf-8")
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                with (routes_dir / "sample_routes.csv").open(encoding="utf-8", newline="") as file:
                    self.assertEqual(["A"], [row["route"] for row in csv.DictReader(file)])
                self.assertEqual(2, route_osrm.call_count)

                paths = [routes_dir / "sample_routes.csv", routes_dir / "sample_routes.geojson"]
                before = [path.read_bytes() for path in paths]
                stop_file.write_text(header + route_a.replace("-2.1", "-2.2"), encoding="utf-8")
                route_osrm.side_effect = routing.requests.ConnectionError("offline")
                self.assertFalse(routing.generate_routes_for_authority("sample", engine="osrm"))
                self.assertEqual(before, [path.read_bytes() for path in paths])

                route_osrm.side_effect = None
                route_osrm.return_value = {}
                self.assertFalse(routing.generate_routes_for_authority("sample", engine="osrm"))
                self.assertEqual(before, [path.read_bytes() for path in paths])

                route_osrm.return_value = None
                self.assertTrue(routing.generate_routes_for_authority("sample", engine="osrm"))
                with (routes_dir / "sample_route_omissions.csv").open(encoding="utf-8", newline="") as file:
                    self.assertIn("could not find", list(csv.DictReader(file))[0]["reason"])


class RouteTripValidationTests(unittest.TestCase):
    def test_expiry_checks_all_stop_records_and_reports_both_categories(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            authority = data_dir / "sample.csv"
            authority.write_text(
                "stop,end\nFirst,2027-02-01\nSecond,2026-12-10\n"
                "Third,2026-12-18\nFourth,2026-12-28\nFifth,\n",
                encoding="utf-8",
            )
            (data_dir / "uk_mobile_library_stops.csv").write_text(
                "stop,end\nDuplicate,2026-12-10\n", encoding="utf-8"
            )
            expired, expiring = validate.timetable_expiry(
                sorted(data_dir.glob("*.csv")), "2026-12-18", "2027-01-17"
            )
            undated = validate.undated_schedules(sorted(data_dir.glob("*.csv")))
        self.assertEqual({"sample": ["2026-12-10"]}, expired)
        self.assertEqual({"sample": ["2026-12-18", "2026-12-28"]}, expiring)
        self.assertEqual({"sample": 1}, undated)

    def test_route_trip_relationships_match_stops(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            routes_dir = data_dir / "routes"
            routes_dir.mkdir()
            with (data_dir / "sample.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=["mobile_name", "route", "stop", "geox", "geoy"])
                writer.writeheader()
                writer.writerows([
                    {"mobile_name": "Book Bus", "route": "Route A", "stop": "First", "geox": "-2.00000", "geoy": "56.00000"},
                    {"mobile_name": "Book Bus", "route": "Route A", "stop": "Second", "geox": "-2.10000", "geoy": "56.10000"},
                ])
            with (routes_dir / "sample_routes.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=["mobile", "route", "origin_stop", "origin_stop_latitude", "origin_stop_longitude", "destination_stop", "destination_stop_latitude", "destination_stop_longitude", "WKT"],
                )
                writer.writeheader()
                writer.writerow({
                    "mobile": "Book Bus",
                    "route": "Route A",
                    "origin_stop": "First",
                    "origin_stop_latitude": "56.00000",
                    "origin_stop_longitude": "-2.00000",
                    "destination_stop": "Second",
                    "destination_stop_latitude": "56.10000",
                    "destination_stop_longitude": "-2.10000",
                    "WKT": "LINESTRING (-2 56,-2.1 56.1)",
                })

            self.assertEqual([], validate.validate_route_trip_files(data_dir))

    def test_reports_unknown_route_and_stop_location(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            routes_dir = data_dir / "routes"
            routes_dir.mkdir()
            with (data_dir / "sample.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=["mobile_name", "route", "stop", "geox", "geoy"])
                writer.writeheader()
                writer.writerow({"mobile_name": "Book Bus", "route": "Route A", "stop": "Known", "geox": "-2.00000", "geoy": "56.00000"})
            with (routes_dir / "sample_routes.csv").open("w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=["mobile", "route", "origin_stop", "origin_stop_latitude", "origin_stop_longitude", "destination_stop", "destination_stop_latitude", "destination_stop_longitude", "WKT"])
                writer.writeheader()
                writer.writerow({
                    "mobile": "Other Bus",
                    "route": "Route B",
                    "origin_stop": "Unknown",
                    "origin_stop_latitude": "56.00000",
                    "origin_stop_longitude": "-2.00000",
                    "destination_stop": "Known",
                    "destination_stop_latitude": "56.00000",
                    "destination_stop_longitude": "-2.00000",
                    "WKT": "LINESTRING (-2 56,-2 56)",
                })

            issues = validate.validate_route_trip_files(data_dir)

            self.assertEqual(3, len(issues))
            self.assertTrue(any("route (sample, Other Bus, Route B)" in issue for issue in issues))
            self.assertTrue(any("origin stop (Unknown" in issue for issue in issues))

    def test_invalid_or_misaligned_geometry_is_reported(self):
        trip = {
            "origin_stop_latitude": "56.0", "origin_stop_longitude": "-2.0",
            "destination_stop_latitude": "56.1", "destination_stop_longitude": "-2.1",
            "WKT": "LINESTRING (-2 56)",
        }
        self.assertIn("at least two", validate._geometry_issue(trip))
        trip["WKT"] = "LINESTRING (-2 56,-2 56)"
        self.assertIn("destination geometry", validate._geometry_issue(trip))


class PlausibilityGapTests(unittest.TestCase):
    def test_detour_flag_shows_gaps_without_claiming_breaks_occurred(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            stops = root / "stops.csv"
            stops.write_text(
                "local_authority,mobile_name,route,stop,geox,geoy,arrival,departure\n"
                "Test,Bus,A,First,-2,56,09:00,09:10\n"
                "Test,Bus,A,Second,-2.2,56,10:10,10:20\n"
                "Test,Bus,A,Third,-2.01,56,11:50,12:00\n",
                encoding="utf-8",
            )
            routes = root / "routes.csv"
            routes.write_text(
                "local_authority,mobile,route,origin_stop,destination_stop,distance,duration\n"
                "Test,Bus,A,First,Second,60000,3600\n", encoding="utf-8",
            )
            with (patch.object(audit_plausibility, "STOPS_CSV", stops),
                  patch.object(audit_plausibility, "ROUTES_CSV", routes),
                  patch.object(audit_plausibility, "ACCURACY_CSV", root / "none.csv"),
                  patch.object(audit_plausibility, "POSTCODE_CENTROIDS", root / "none.json"),
                  patch.object(audit_plausibility, "OUT_CSV", root / "out.csv")):
                flags = audit_plausibility.run()
            self.assertEqual(["long_leg", "route_detour_reversal"], [f["check_type"] for f in flags])
            self.assertIn("timetable gap: 60 min", flags[0]["detail"])
            self.assertIn("long journeys can be genuine", flags[0]["detail"])
            self.assertIn("60 min / 90 min", flags[1]["detail"])
            self.assertIn("Breaks, refuelling or other unlisted activity may", flags[1]["detail"])

    def test_does_not_check_legs_or_detours_across_unlocated_stops(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            stops = root / "stops.csv"
            stops.write_text(
                "local_authority,mobile_name,route,stop,geox,geoy,arrival,departure\n"
                "Test,Bus,A,First,-2,56,09:00,09:10\n"
                "Test,Bus,A,Second,-2.2,56,09:20,09:30\n"
                "Test,Bus,A,Visit,,,09:40,09:50\n"
                "Test,Bus,A,Third,-2.01,56,10:00,10:10\n",
                encoding="utf-8",
            )
            routes = root / "routes.csv"
            routes.write_text(
                "local_authority,mobile,route,origin_stop,destination_stop,distance,duration\n"
                "Test,Bus,A,Second,Third,60000,7200\n", encoding="utf-8",
            )
            with (patch.object(audit_plausibility, "STOPS_CSV", stops),
                  patch.object(audit_plausibility, "ROUTES_CSV", routes),
                  patch.object(audit_plausibility, "ACCURACY_CSV", root / "none.csv"),
                  patch.object(audit_plausibility, "POSTCODE_CENTROIDS", root / "none.json"),
                  patch.object(audit_plausibility, "OUT_CSV", root / "out.csv")):
                self.assertEqual([], audit_plausibility.run())


class CombineRoutesTests(unittest.TestCase):
    def test_requires_and_combines_omission_reports(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir) / "data"
            routes_dir = data_dir / "routes"
            routes_dir.mkdir(parents=True)
            (routes_dir / "sample_routes.csv").write_text("mobile,route\n", encoding="utf-8")
            (routes_dir / "sample_routes.geojson").write_text('{"type":"FeatureCollection","features":[]}', encoding="utf-8")

            with patch.object(routing, "DATA_DIR", data_dir), patch.object(routing, "ROUTES_DIR", routes_dir):
                with self.assertRaisesRegex(ValueError, "Missing route omission report"):
                    routing.combine_routes()
                self.assertFalse((data_dir / "uk_mobile_library_routes.csv").exists())

                (routes_dir / "sample_route_omissions.csv").write_text(
                    "mobile,route,reason\nBus,Route A,overlap\n", encoding="utf-8"
                )
                routing.combine_routes()

            with (data_dir / "uk_mobile_library_route_omissions.csv").open(encoding="utf-8", newline="") as file:
                omissions = list(csv.DictReader(file))
            self.assertEqual([{"dataset_slug": "sample", "mobile": "Bus", "route": "Route A", "reason": "overlap"}], omissions)

    def test_partial_sections_are_counted_once_per_route_group(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "routes.geojson"
            base = {"local_authority": "Sample", "local_authority_code": "X",
                    "mobile": "Bus", "route": "A", "route_status": "partial"}
            path.write_text(json.dumps({"features": [
                {"properties": {**base, "section": 1}},
                {"properties": {**base, "section": 2}},
                {"properties": {**base, "local_authority": "Other", "section": 1}},
                {"properties": {**base, "route": "B", "route_status": "complete"}},
            ]}), encoding="utf-8")
            self.assertEqual(2, count_partial_route_groups(path))


if __name__ == "__main__":
    unittest.main()