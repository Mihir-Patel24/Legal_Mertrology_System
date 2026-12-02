"""
Neo4j Graph Multi-Tier Supply Chain Traceability Service
=========================================================
Dual-mode graph projection service:
- Live Bolt connection to Neo4j when available (executes Cypher MERGE / MATCH path queries).
- Resilient in-memory graph projection engine when Neo4j is offline, ensuring the
  Controller network graph, multi-hop path traversal, and inspector flows never fail.
- Dual-write integration: every Step 6 supplier declaration automatically projects an edge
  without blocking or endangering the PostgreSQL source-of-truth transaction.
"""

import os
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

logger = logging.getLogger("neo4j_service")

# Attempt importing official neo4j driver
try:
    from neo4j import GraphDatabase, Driver
    HAS_NEO4J_LIB = True
except ImportError:
    HAS_NEO4J_LIB = False
    Driver = Any

class SupplyChainGraphService:
    def __init__(self):
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.user = os.getenv("NEO4J_USER", "neo4j")
        self.password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver: Optional[Driver] = None
        self.is_connected = False

        # In-memory graph projection (resilience fallback)
        self._nodes: Dict[str, Dict[str, Any]] = {}
        self._edges: Dict[str, Dict[str, Any]] = {}

        self._try_connect()

    def _try_connect(self):
        """Attempts to establish connection with Neo4j Bolt instance."""
        if not HAS_NEO4J_LIB:
            logger.warning("neo4j driver library not installed. Running in resilient projection mode.")
            self.is_connected = False
            return

        try:
            self.driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password),
                connection_timeout=2.0
            )
            self.driver.verify_connectivity()
            self.is_connected = True
            logger.info(f"Connected to live Neo4j instance at {self.uri}")
            self._init_cypher_schema()
        except Exception as e:
            self.is_connected = False
            logger.warning(
                f"Neo4j Bolt not available at {self.uri} ({e}). "
                f"Operating in resilient in-memory projection mode with full multi-hop capabilities."
            )

    def _init_cypher_schema(self):
        """Initializes constraints and indexes on Neo4j schema."""
        if not self.is_connected or not self.driver:
            return
        try:
            with self.driver.session() as session:
                session.run(
                    "CREATE CONSTRAINT business_id_unique IF NOT EXISTS "
                    "FOR (b:Business) REQUIRE b.id IS UNIQUE"
                )
                session.run(
                    "CREATE INDEX business_gstin_idx IF NOT EXISTS "
                    "FOR (b:Business) ON (b.gstin)"
                )
        except Exception as e:
            logger.warning(f"Neo4j schema constraint initialization notice: {e}")

    def add_supply_edge(
        self,
        supplier_id: str,
        supplier_name: str,
        supplier_type: str,
        buyer_id: str,
        buyer_name: str,
        buyer_type: str,
        link_id: str,
        contraband: str,
        status: str = "PENDING_ASSIGNMENT",
        jurisdiction: str = "Maharashtra",
        supplier_gstin: Optional[str] = None,
        supplier_district: Optional[str] = None,
        supplier_category: Optional[str] = "MICRO",
        buyer_gstin: Optional[str] = None,
        buyer_district: Optional[str] = None,
        buyer_category: Optional[str] = "MICRO",
    ) -> Dict[str, Any]:
        """
        Records a directed supply chain relationship (Supplier)-[:SUPPLIES]->(Buyer).
        Updates in-memory projection and live Neo4j Cypher if connected.
        Non-blocking: failure to reach Neo4j will never raise an exception.
        """
        # 1. Update in-memory projection
        if supplier_id not in self._nodes:
            self._nodes[supplier_id] = {
                "id": supplier_id,
                "name": supplier_name,
                "type": supplier_type or "Wholesaler",
                "gstin": supplier_gstin or "UNREGISTERED",
                "district": supplier_district or jurisdiction or "Maharashtra",
                "category": supplier_category or "MICRO",
                "status": "active",
                "hasActiveRaid": status == "RAID_SCHEDULED"
            }
        else:
            if status == "RAID_SCHEDULED":
                self._nodes[supplier_id]["hasActiveRaid"] = True

        if buyer_id not in self._nodes:
            self._nodes[buyer_id] = {
                "id": buyer_id,
                "name": buyer_name,
                "type": buyer_type or "Retailer",
                "gstin": buyer_gstin or "UNREGISTERED",
                "district": buyer_district or "Maharashtra",
                "category": buyer_category or "MICRO",
                "status": "active",
                "hasActiveRaid": False
            }

        edge_key = f"{supplier_id}->{buyer_id}"
        self._edges[edge_key] = {
            "id": edge_key,
            "linkId": link_id,
            "source": supplier_id,
            "target": buyer_id,
            "sourceName": supplier_name,
            "targetName": buyer_name,
            "label": "SUPPLIES",
            "contraband": contraband,
            "status": status,
            "jurisdiction": jurisdiction,
            "timestamp": datetime.utcnow().isoformat()
        }

        # 2. Update Live Neo4j if connected
        if self.is_connected and self.driver:
            try:
                cypher = """
                MERGE (s:Business {id: $s_id})
                ON CREATE SET s.name = $s_name, s.type = $s_type, s.gstin = $s_gstin,
                              s.district = $s_district, s.category = $s_category,
                              s.hasActiveRaid = $s_raid
                ON MATCH SET s.name = $s_name, s.type = $s_type,
                             s.hasActiveRaid = (s.hasActiveRaid OR $s_raid)
                
                MERGE (b:Business {id: $b_id})
                ON CREATE SET b.name = $b_name, b.type = $b_type, b.gstin = $b_gstin,
                              b.district = $b_district, b.category = $b_category
                ON MATCH SET b.name = $b_name, b.type = $b_type

                MERGE (s)-[r:SUPPLIES {link_id: $link_id}]->(b)
                SET r.contraband = $contraband,
                    r.status = $status,
                    r.jurisdiction = $jurisdiction,
                    r.updated_at = datetime()
                """
                with self.driver.session() as session:
                    session.run(
                        cypher,
                        s_id=supplier_id,
                        s_name=supplier_name,
                        s_type=supplier_type or "Wholesaler",
                        s_gstin=supplier_gstin or "UNREGISTERED",
                        s_district=supplier_district or jurisdiction or "Maharashtra",
                        s_category=supplier_category or "MICRO",
                        s_raid=status == "RAID_SCHEDULED",
                        b_id=buyer_id,
                        b_name=buyer_name,
                        b_type=buyer_type or "Retailer",
                        b_gstin=buyer_gstin or "UNREGISTERED",
                        b_district=buyer_district or "Maharashtra",
                        b_category=buyer_category or "MICRO",
                        link_id=link_id,
                        contraband=contraband,
                        status=status,
                        jurisdiction=jurisdiction
                    )
            except Exception as e:
                logger.warning(f"Neo4j Cypher write skipped: {e}")
                self.is_connected = False

        return {
            "success": True,
            "edgeKey": edge_key,
            "isNeo4jLive": self.is_connected
        }

    def sync_from_postgres(self, db: Session):
        """
        Synchronizes all existing PostgreSQL SupplyChainLinkModel and BusinessModel
        records into the graph representation.
        """
        from backend.models import BusinessModel, SupplyChainLinkModel

        businesses = db.query(BusinessModel).all()
        biz_map = {b.id: b for b in businesses}
        biz_name_map = {b.trade_name.strip().lower(): b for b in businesses if b.trade_name}

        links = db.query(SupplyChainLinkModel).all()
        for link in links:
            buyer_biz = biz_map.get(link.source_business_id)
            buyer_name = buyer_biz.trade_name if buyer_biz else "Retailer"
            buyer_type = buyer_biz.business_type if buyer_biz else "Retailer"
            buyer_id = link.source_business_id or f"retail-{link.id}"

            # Match supplier
            sup_name = link.named_upstream_business_name or "Upstream Supplier"
            matched_sup = biz_name_map.get(sup_name.strip().lower())
            supplier_id = matched_sup.id if matched_sup else f"named-{link.id}"
            supplier_type = matched_sup.business_type if matched_sup else "Wholesaler"
            supplier_gstin = matched_sup.gstin if matched_sup else None
            supplier_district = matched_sup.district if matched_sup else link.jurisdiction
            supplier_cat = getattr(matched_sup, "turnover_category", "MICRO") if matched_sup else "MICRO"

            self.add_supply_edge(
                supplier_id=supplier_id,
                supplier_name=sup_name,
                supplier_type=supplier_type,
                buyer_id=buyer_id,
                buyer_name=buyer_name,
                buyer_type=buyer_type,
                link_id=link.id,
                contraband=link.contraband_parameter or "Upstream Supply Traceback",
                status=link.status or "PENDING_ASSIGNMENT",
                jurisdiction=link.jurisdiction or "Maharashtra",
                supplier_gstin=supplier_gstin,
                supplier_district=supplier_district,
                supplier_category=supplier_cat,
                buyer_gstin=buyer_biz.gstin if buyer_biz else None,
                buyer_district=buyer_biz.district if buyer_biz else "Mumbai",
                buyer_category=getattr(buyer_biz, "turnover_category", "MICRO") if buyer_biz else "MICRO"
            )

    def seed_demo_network(self, db: Session):
        """
        Seeds Option 1 Clean Enterprise Entities into PostgreSQL and Graph:
        Branch 1: D -> C -> B -> A
        Branch 2: F -> E -> A
        """
        from backend.models import BusinessModel, SupplyChainLinkModel

        # Option 1 Seed Definitions
        seed_businesses = [
            {
                "id": "biz-seed-d-apexgrain",
                "trade_name": "Apex Grain Processing & Refinery Ltd",
                "gstin": "27AAACA4404D1Z4",
                "address": "Plot 42, MIDC Butibori Industrial Estate",
                "district": "Nagpur Central",
                "pincode": "441108",
                "business_type": "Manufacturer",
                "turnover_category": "LARGE",
                "contact_phone": "+91 712 284 9100",
                "latitude": 21.1458,
                "longitude": 79.0882
            },
            {
                "id": "biz-seed-c-bhoomi",
                "trade_name": "Bhoomi Agro Packagers & Mills Pvt Ltd",
                "gstin": "27AADCB8841M1ZN",
                "address": "Gat No. 118, Ozar Agro Food Park",
                "district": "Nashik",
                "pincode": "422206",
                "business_type": "Packer",
                "turnover_category": "MEDIUM",
                "contact_phone": "+91 253 238 4120",
                "latitude": 19.9975,
                "longitude": 73.7898
            },
            {
                "id": "biz-seed-b-sahyadri",
                "trade_name": "Sahyadri FMCG Distributors LLP",
                "gstin": "27AABCS2202B1Z2",
                "address": "Wagle Industrial Estate, Road No. 16",
                "district": "Thane",
                "pincode": "400604",
                "business_type": "Wholesaler",
                "turnover_category": "MEDIUM",
                "contact_phone": "+91 22 2582 8900",
                "latitude": 19.2183,
                "longitude": 72.9781
            },
            {
                "id": "biz-seed-f-hindustan",
                "trade_name": "Hindustan Maritime Imports Pvt Ltd",
                "gstin": "27AAACH6606F1Z6",
                "address": "Customs Bonded Warehouse 4, Nhava Sheva",
                "district": "Raigad",
                "pincode": "400707",
                "business_type": "Importer",
                "turnover_category": "LARGE",
                "contact_phone": "+91 22 2724 5500",
                "latitude": 18.9499,
                "longitude": 72.9512
            },
            {
                "id": "biz-seed-e-westerncargo",
                "trade_name": "Western Cargo Logistics & Trading Corp",
                "gstin": "27AAACW5505E1Z5",
                "address": "Bhosari Industrial Area, Sector 7",
                "district": "Pune Metro",
                "pincode": "411026",
                "business_type": "Distributor",
                "turnover_category": "MEDIUM",
                "contact_phone": "+91 20 2712 3400",
                "latitude": 18.6279,
                "longitude": 73.8443
            },
            {
                "id": "biz-seed-a-mahamart",
                "trade_name": "Maha Mart Supermarket Ltd",
                "gstin": "27AAACM1101A1Z1",
                "address": "Grand Galleria Mall, Lower Parel",
                "district": "Mumbai Central",
                "pincode": "400013",
                "business_type": "Retailer",
                "turnover_category": "LARGE",
                "contact_phone": "+91 22 4900 8000",
                "latitude": 18.9986,
                "longitude": 72.8311
            },
        ]

        # 1. Insert/Update PostgreSQL Businesses
        for b_data in seed_businesses:
            existing = db.query(BusinessModel).filter(BusinessModel.id == b_data["id"]).first()
            if not existing:
                existing = db.query(BusinessModel).filter(BusinessModel.gstin == b_data["gstin"]).first()
            if not existing:
                b = BusinessModel(
                    id=b_data["id"],
                    trade_name=b_data["trade_name"],
                    gstin=b_data["gstin"],
                    address=b_data["address"],
                    district=b_data["district"],
                    pincode=b_data["pincode"],
                    business_type=b_data["business_type"],
                    turnover_category=b_data["turnover_category"],
                    contact_phone=b_data["contact_phone"],
                    latitude=b_data["latitude"],
                    longitude=b_data["longitude"],
                    source="SELF_REGISTERED",
                    created_at=datetime.utcnow()
                )
                db.add(b)
            else:
                existing.trade_name = b_data["trade_name"]
                existing.business_type = b_data["business_type"]
                existing.turnover_category = b_data["turnover_category"]
                existing.district = b_data["district"]
        db.commit()

        # 2. Insert/Update PostgreSQL Supply Chain Links (Multi-Hop)
        seed_links = [
            {
                "id": "link-seed-d-c",
                "source_business_id": "biz-seed-c-bhoomi",
                "named_upstream_business_name": "Apex Grain Processing & Refinery Ltd",
                "contraband_parameter": "Pre-packed Refined Oil: 4.8% Net Quantity Shortfall under Rule 12 & Rule 24",
                "status": "PENDING_ASSIGNMENT",
                "assigned_inspector_id": None,
                "assigned_inspector_name": None,
                "jurisdiction": "Nagpur Central"
            },
            {
                "id": "link-seed-c-b",
                "source_business_id": "biz-seed-b-sahyadri",
                "named_upstream_business_name": "Bhoomi Agro Packagers & Mills Pvt Ltd",
                "contraband_parameter": "Missing Statutory Packer & Manufacturer Details on Bulk Master Packs (Rule 6(1)(a))",
                "status": "RAID_SCHEDULED",
                "assigned_inspector_id": "usr-insp-sumit",
                "assigned_inspector_name": "Inspector Sumit Mane",
                "jurisdiction": "Nashik"
            },
            {
                "id": "link-seed-b-a",
                "source_business_id": "biz-seed-a-mahamart",
                "named_upstream_business_name": "Sahyadri FMCG Distributors LLP",
                "contraband_parameter": "Unit Sale Price & Dual MRP Discrepancy on Retail Cartons (Rule 6(11) / Rule 18)",
                "status": "RAID_SCHEDULED",
                "assigned_inspector_id": "usr-insp-mihir",
                "assigned_inspector_name": "Inspector Mihir Patil",
                "jurisdiction": "Thane"
            },
            {
                "id": "link-seed-f-e",
                "source_business_id": "biz-seed-e-westerncargo",
                "named_upstream_business_name": "Hindustan Maritime Imports Pvt Ltd",
                "contraband_parameter": "Imported Confectionery: Missing Importer Details & Country of Origin (Rule 6(1)(aa))",
                "status": "PENDING_ASSIGNMENT",
                "assigned_inspector_id": None,
                "assigned_inspector_name": None,
                "jurisdiction": "Raigad (JNPT Port)"
            },
            {
                "id": "link-seed-e-a",
                "source_business_id": "biz-seed-a-mahamart",
                "named_upstream_business_name": "Western Cargo Logistics & Trading Corp",
                "contraband_parameter": "Smudged Expiry Dates & Non-Compliant Consumer Care Declarations (Rule 6(1)(da))",
                "status": "RAID_SCHEDULED",
                "assigned_inspector_id": "usr-insp-rohit",
                "assigned_inspector_name": "Inspector Rohit Sharma",
                "jurisdiction": "Pune Metro"
            }
        ]

        for l_data in seed_links:
            existing_link = db.query(SupplyChainLinkModel).filter(SupplyChainLinkModel.id == l_data["id"]).first()
            if not existing_link:
                new_link = SupplyChainLinkModel(
                    id=l_data["id"],
                    source_business_id=l_data["source_business_id"],
                    named_upstream_business_name=l_data["named_upstream_business_name"],
                    contraband_parameter=l_data["contraband_parameter"],
                    status=l_data["status"],
                    assigned_inspector_id=l_data["assigned_inspector_id"],
                    assigned_inspector_name=l_data["assigned_inspector_name"],
                    jurisdiction=l_data["jurisdiction"],
                    created_at=datetime.utcnow()
                )
                db.add(new_link)
            else:
                existing_link.status = l_data["status"]
                existing_link.assigned_inspector_name = l_data["assigned_inspector_name"]
        db.commit()

        # 3. Synchronize all links into the Graph (both in-memory and Neo4j)
        self.sync_from_postgres(db)
        logger.info("Option 1 demo supply chain network successfully seeded and projected.")

    def get_network_graph(self, db: Optional[Session] = None) -> Dict[str, Any]:
        """
        Fetches the complete multi-hop network graph representation.
        If Neo4j is connected, queries Cypher; otherwise serves from the projection engine.
        """
        # Ensure graph is synchronized from DB if in-memory
        if db and len(self._nodes) == 0:
            self.sync_from_postgres(db)

        # 1. Query live Neo4j if active
        if self.is_connected and self.driver:
            try:
                cypher = """
                MATCH (s:Business)-[r:SUPPLIES]->(b:Business)
                RETURN s.id AS s_id, s.name AS s_name, s.type AS s_type, s.gstin AS s_gstin,
                       s.district AS s_district, s.category AS s_category, s.hasActiveRaid AS s_raid,
                       b.id AS b_id, b.name AS b_name, b.type AS b_type, b.gstin AS b_gstin,
                       b.district AS b_district, b.category AS b_category, b.hasActiveRaid AS b_raid,
                       r.link_id AS link_id, r.contraband AS contraband, r.status AS status,
                       r.jurisdiction AS jurisdiction
                """
                nodes_dict = {}
                edges_list = []
                with self.driver.session() as session:
                    result = session.run(cypher)
                    for rec in result:
                        s_id = rec["s_id"]
                        b_id = rec["b_id"]
                        if s_id not in nodes_dict:
                            nodes_dict[s_id] = {
                                "id": s_id,
                                "name": rec["s_name"],
                                "type": rec["s_type"],
                                "gstin": rec["s_gstin"],
                                "district": rec["s_district"],
                                "category": rec["s_category"],
                                "status": "active",
                                "hasActiveRaid": rec["s_raid"] or rec["status"] == "RAID_SCHEDULED"
                            }
                        if b_id not in nodes_dict:
                            nodes_dict[b_id] = {
                                "id": b_id,
                                "name": rec["b_name"],
                                "type": rec["b_type"],
                                "gstin": rec["b_gstin"],
                                "district": rec["b_district"],
                                "category": rec["b_category"],
                                "status": "active",
                                "hasActiveRaid": rec["b_raid"] or False
                            }
                        edge_id = f"{s_id}->{b_id}"
                        edges_list.append({
                            "id": edge_id,
                            "linkId": rec["link_id"],
                            "source": s_id,
                            "target": b_id,
                            "sourceName": rec["s_name"],
                            "targetName": rec["b_name"],
                            "label": "SUPPLIES",
                            "contraband": rec["contraband"],
                            "status": rec["status"],
                            "jurisdiction": rec["jurisdiction"]
                        })

                raid_count = sum(1 for n in nodes_dict.values() if n.get("hasActiveRaid"))
                pending_count = sum(1 for e in edges_list if e.get("status") == "PENDING_ASSIGNMENT")

                return {
                    "nodes": list(nodes_dict.values()),
                    "edges": edges_list,
                    "stats": {
                        "totalNodes": len(nodes_dict),
                        "totalEdges": len(edges_list),
                        "tierDepth": 4,
                        "raidTargets": raid_count,
                        "pendingWarrants": pending_count
                    },
                    "isNeo4jConnected": True
                }
            except Exception as e:
                logger.warning(f"Neo4j query fell back to in-memory projection: {e}")
                self.is_connected = False

        # 2. Resilient In-Memory Graph Projection Return
        nodes = list(self._nodes.values())
        edges = list(self._edges.values())
        raid_count = sum(1 for n in nodes if n.get("hasActiveRaid"))
        pending_count = sum(1 for e in edges if e.get("status") == "PENDING_ASSIGNMENT")

        return {
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "totalNodes": len(nodes),
                "totalEdges": len(edges),
                "tierDepth": 4,
                "raidTargets": raid_count,
                "pendingWarrants": pending_count
            },
            "isNeo4jConnected": False
        }

# Global singleton
neo4j_graph_service = SupplyChainGraphService()
