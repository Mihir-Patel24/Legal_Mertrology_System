"""
₹10 Coin Font-Size Calibration Service for Legal Metrology Inspection
Complies with Legal Metrology (Packaged Commodities) Rules, 2011 - Rule 7 Table-I

Physics & Geometry:
- Reference Object: ₹10 Indian Coin (Official RBI Specification: Diameter = 27.0 mm)
- Camera Perspective: Perspective projection turns circular coin into an ellipse.
- Eccentricity: e = sqrt(1 - (b/a)^2), where a = semi-major axis, b = semi-minor axis.
- Tilt Threshold: e <= 0.45 (~26.7° tilt angle). Coins with e > 0.45 are rejected.
- PPM Scale: pixels_per_mm = (2 * a) / 27.0 mm.
- Text Height: Measured from RapidOCR bounding boxes converted to mm via PPM.
"""

import math
import os
from typing import Dict, Any, List, Optional, Tuple
import cv2
import numpy as np

# Official RBI Specification
COIN_DIAMETER_MM = 27.0

# Mathematical Tilt Rejection Threshold
# e = sqrt(1 - (b/a)^2). For e=0.45, b/a ~ 0.893 (cos 26.7°)
ECCENTRICITY_THRESHOLD = 0.45

# Borderline Margin: 12.5% below required statutory height
BORDERLINE_MARGIN_PERCENT = 0.125

# Rule 7 Table-I Minimum Height Standards (in mm)
RULE_7_TABLE_I = {
    "band_1": {
        "label": "<= 50 cm²",
        "min_area": 0,
        "max_area": 50,
        "min_height_normal": 1.0,
        "min_height_blown_molded": 2.0,
    },
    "band_2": {
        "label": "50 to 100 cm²",
        "min_area": 50,
        "max_area": 100,
        "min_height_normal": 1.5,
        "min_height_blown_molded": 3.0,
    },
    "band_3": {
        "label": "100 to 500 cm² (Default)",
        "min_area": 100,
        "max_area": 500,
        "min_height_normal": 2.5,
        "min_height_blown_molded": 4.0,
        "is_default": True,
    },
    "band_4": {
        "label": "500 to 2500 cm²",
        "min_area": 500,
        "max_area": 2500,
        "min_height_normal": 4.0,
        "min_height_blown_molded": 6.0,
    },
    "band_5": {
        "label": "> 2500 cm²",
        "min_area": 2500,
        "max_area": 999999,
        "min_height_normal": 6.0,
        "min_height_blown_molded": 6.0,
    },
}

DEFAULT_BAND = "band_3"


class FontCalibrationService:
    """
    Sub-step service for ₹10 coin detection and text font-size verification
    under Rule 7 Table-I of Legal Metrology (Packaged Commodities) Rules, 2011.
    """

    def __init__(self):
        self.coin_diameter_mm = COIN_DIAMETER_MM
        self.eccentricity_threshold = ECCENTRICITY_THRESHOLD
        self.borderline_margin = BORDERLINE_MARGIN_PERCENT

    def detect_coin_in_image(self, image_path: str) -> Dict[str, Any]:
        """
        Detects a ₹10 coin in an image file.
        Returns detection metadata including center, major/minor axes, eccentricity,
        pixels_per_mm, tilt status, and bounding box.
        """
        if not os.path.exists(image_path):
            return {"detected": False, "reason": "Image file not found"}

        image = cv2.imread(image_path)
        if image is None:
            return {"detected": False, "reason": "Failed to decode image"}

        h_img, w_img = image.shape[:2]
        img_area = h_img * w_img

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray, (7, 7), 1.5)

        # Multi-threshold detection strategy (Adaptive & Canny) to handle diverse lighting
        candidates = []

        # Strategy A: Canny edge detector + Contours
        for low_th, high_th in [(30, 100), (50, 150), (80, 200)]:
            edges = cv2.Canny(blurred, low_th, high_th)
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
            dilated = cv2.dilate(edges, kernel, iterations=1)
            contours, _ = cv2.findContours(dilated, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            for cnt in contours:
                cand = self._evaluate_contour_as_coin(cnt, img_area)
                if cand:
                    candidates.append(cand)

        # Strategy B: Adaptive Thresholding
        adapt = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 15, 3
        )
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        opened = cv2.morphologyEx(adapt, cv2.MORPH_OPEN, kernel, iterations=1)
        contours, _ = cv2.findContours(opened, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in contours:
            cand = self._evaluate_contour_as_coin(cnt, img_area)
            if cand:
                candidates.append(cand)

        # Strategy C: Hough Circles fallback (only if contour fitting found no candidates)
        if not candidates:
            min_r = max(15, int(min(h_img, w_img) * 0.03))
            max_r = int(min(h_img, w_img) * 0.45)
            hough_circles = cv2.HoughCircles(
                blurred,
                cv2.HOUGH_GRADIENT,
                dp=1.2,
                minDist=min_r * 2,
                param1=100,
                param2=45,
                minRadius=min_r,
                maxRadius=max_r,
            )
            if hough_circles is not None:
                for c in np.round(hough_circles[0, :]).astype("int"):
                    cx, cy, r = c[0], c[1], c[2]
                    major_diam = 2.0 * r
                    minor_diam = 2.0 * r
                    candidates.append({
                        "center": (int(cx), int(cy)),
                        "major_diameter_px": float(major_diam),
                        "minor_diameter_px": float(minor_diam),
                        "eccentricity": 0.0,
                        "circularity": 1.0,
                        "area_px": float(math.pi * r * r),
                        "angle": 0.0,
                        "confidence": 0.60,
                    })

        if not candidates:
            return {
                "detected": False,
                "status": "not_detected",
                "message": "No ₹10 calibration coin detected in image."
            }

        # Filter by plausible area (0.3% to 35% of image)
        valid_candidates = [
            c for c in candidates
            if 0.003 * img_area <= c["area_px"] <= 0.35 * img_area
        ]
        if not valid_candidates:
            valid_candidates = candidates

        # Group concentric candidates (e.g. ₹10 outer ring vs inner core)
        # The RBI 27mm spec refers to the outermost boundary of the coin.
        # If multiple candidates share approximately the same center, pick the largest (outermost).
        grouped_candidates = []
        for c in valid_candidates:
            cx, cy = c["center"]
            matched_group = None
            for group in grouped_candidates:
                gcx, gcy = group["center"]
                dist = math.hypot(cx - gcx, cy - gcy)
                max_r = max(c["major_diameter_px"], group["major_diameter_px"]) / 2.0
                if dist < 0.30 * max_r:  # Within 30% of radius: concentric
                    matched_group = group
                    break
            if matched_group:
                # Keep the candidate with larger diameter (outer boundary of coin)
                if c["major_diameter_px"] > matched_group["major_diameter_px"]:
                    matched_group.update(c)
            else:
                grouped_candidates.append(dict(c))

        # Score remaining candidates: prefer circularity, low eccentricity, and solid edge definition
        def candidate_score(c):
            ecc_penalty = max(0.0, c["eccentricity"] - 0.45) * 3.0
            return (c.get("confidence", 0.8) * c.get("circularity", 0.8)) - ecc_penalty

        best = max(grouped_candidates, key=candidate_score)

        major_diam = best["major_diameter_px"]
        minor_diam = best["minor_diameter_px"]
        eccentricity = best["eccentricity"]
        pixels_per_mm = major_diam / self.coin_diameter_mm

        # Check tilt rejection
        tilt_rejected = eccentricity > self.eccentricity_threshold
        # Estimated tilt angle: theta = arccos(minor / major) in degrees
        ratio = min(1.0, max(0.0, minor_diam / major_diam)) if major_diam > 0 else 1.0
        tilt_angle_deg = math.degrees(math.acos(ratio))

        result = {
            "detected": True,
            "status": "tilt_rejected" if tilt_rejected else "calibrated",
            "coin_diameter_mm": self.coin_diameter_mm,
            "measured_diameter_px": round(major_diam, 2),
            "minor_diameter_px": round(minor_diam, 2),
            "pixels_per_mm": round(pixels_per_mm, 3),
            "eccentricity": round(eccentricity, 3),
            "tilt_angle_degrees": round(tilt_angle_deg, 1),
            "tilt_rejected": tilt_rejected,
            "center": best["center"],
            "circularity": round(best["circularity"], 3),
        }

        if tilt_rejected:
            result["message"] = (
                f"Coin captured at excessive angle (tilt ~{tilt_angle_deg:.1f}°, "
                f"eccentricity {eccentricity:.2f} > {self.eccentricity_threshold}). "
                "Retake photo flat on package."
            )
        else:
            result["message"] = (
                f"₹10 coin calibrated successfully: {pixels_per_mm:.2f} px/mm "
                f"(tilt ~{tilt_angle_deg:.1f}°)."
            )

        return result

    def _evaluate_contour_as_coin(self, cnt, img_area: float) -> Optional[Dict[str, Any]]:
        """Checks if a contour fits the geometric properties of a circular/mildly elliptical coin."""
        if len(cnt) < 5:
            return None

        area = cv2.contourArea(cnt)
        if area < 300 or area > 0.40 * img_area:
            return None

        perimeter = cv2.arcLength(cnt, True)
        if perimeter <= 0:
            return None

        circularity = 4.0 * math.pi * (area / (perimeter * perimeter))
        # Coin or mild ellipse must have circularity >= 0.55
        if circularity < 0.55:
            return None

        try:
            ellipse = cv2.fitEllipse(cnt)
            (cx, cy), (d1, d2), angle = ellipse
            major_d = max(d1, d2)
            minor_d = min(d1, d2)
            if major_d <= 0 or minor_d <= 0:
                return None

            # Semi-axes
            a = major_d / 2.0
            b = minor_d / 2.0
            ratio = min(1.0, b / a)
            eccentricity = math.sqrt(max(0.0, 1.0 - (ratio * ratio)))

            # Ellipse area check
            ellipse_area = math.pi * a * b
            area_fill_ratio = area / ellipse_area if ellipse_area > 0 else 0
            if area_fill_ratio < 0.70 or area_fill_ratio > 1.30:
                return None

            confidence = min(1.0, circularity * area_fill_ratio)

            return {
                "center": (int(cx), int(cy)),
                "major_diameter_px": float(major_d),
                "minor_diameter_px": float(minor_d),
                "eccentricity": float(eccentricity),
                "circularity": float(circularity),
                "area_px": float(area),
                "angle": float(angle),
                "confidence": float(confidence),
            }
        except Exception:
            return None

    def calculate_text_box_height_px(self, box: List[List[float]]) -> float:
        """
        Computes text height in pixels from a 4-point bounding box [[x1,y1],[x2,y2],[x3,y3],[x4,y4]].
        Measures the average distance between top and bottom edge pairs.
        """
        try:
            p1, p2, p3, p4 = box[0], box[1], box[2], box[3]
            # Height between p1-p4 (left edge) and p2-p3 (right edge)
            h_left = math.sqrt((p4[0] - p1[0]) ** 2 + (p4[1] - p1[1]) ** 2)
            h_right = math.sqrt((p3[0] - p2[0]) ** 2 + (p3[1] - p2[1]) ** 2)
            return (h_left + h_right) / 2.0
        except Exception:
            return 0.0

    def evaluate_compliance(
        self,
        coin_detection: Dict[str, Any],
        raw_boxes: List[Dict[str, Any]],
        pdp_band_key: str = DEFAULT_BAND,
        is_blown_or_molded: bool = False,
    ) -> Dict[str, Any]:
        """
        Evaluates text height compliance against Rule 7 Table-I.
        
        Borderline Logic:
        If measured text height is within 12.5% below required threshold,
        flags as 'borderline' (inspector review needed), does NOT auto-insert violation.
        """
        band_info = RULE_7_TABLE_I.get(pdp_band_key, RULE_7_TABLE_I[DEFAULT_BAND])
        required_height_mm = (
            band_info["min_height_blown_molded"]
            if is_blown_or_molded
            else band_info["min_height_normal"]
        )
        borderline_min_mm = required_height_mm * (1.0 - self.borderline_margin)

        # If coin was not detected or tilt rejected
        if not coin_detection.get("detected"):
            return {
                "calibrated": False,
                "status": "not_calibrated",
                "reason": "no_coin",
                "pdp_band": pdp_band_key,
                "pdp_band_label": band_info["label"],
                "required_height_mm": required_height_mm,
                "borderline_threshold_mm": round(borderline_min_mm, 2),
                "measured_lines": [],
                "summary": "₹10 coin not detected; font-size calibration skipped.",
                "is_violation": False,
                "is_borderline": False,
            }

        if coin_detection.get("tilt_rejected"):
            return {
                "calibrated": False,
                "status": "tilt_rejected",
                "reason": "excessive_tilt",
                "tilt_angle_degrees": coin_detection.get("tilt_angle_degrees"),
                "eccentricity": coin_detection.get("eccentricity"),
                "pdp_band": pdp_band_key,
                "pdp_band_label": band_info["label"],
                "required_height_mm": required_height_mm,
                "borderline_threshold_mm": round(borderline_min_mm, 2),
                "measured_lines": [],
                "summary": coin_detection.get("message", "Coin tilt angle too sharp for calibration."),
                "is_violation": False,
                "is_borderline": False,
            }

        pixels_per_mm = coin_detection.get("pixels_per_mm", 1.0)
        if pixels_per_mm <= 0:
            return {
                "calibrated": False,
                "status": "not_calibrated",
                "reason": "invalid_scale",
                "summary": "Invalid pixels per millimeter scale calculated.",
                "is_violation": False,
                "is_borderline": False,
            }

        # Measure text heights from bounding boxes
        measured_lines = []
        coin_center = coin_detection.get("center")
        coin_radius = coin_detection.get("measured_diameter_px", 100) / 2.0

        for item in raw_boxes:
            box = item.get("box")
            text = item.get("text", "").strip()
            if not box or len(box) < 4 or not text:
                continue

            # Exclude text located directly inside the coin (e.g. "10", "RUPEES")
            if coin_center:
                bx = sum(p[0] for p in box) / 4.0
                by = sum(p[1] for p in box) / 4.0
                dist_to_coin = math.sqrt((bx - coin_center[0]) ** 2 + (by - coin_center[1]) ** 2)
                if dist_to_coin < (coin_radius * 1.05):
                    continue

            h_px = self.calculate_text_box_height_px(box)
            if h_px < 4.0:  # Noise threshold
                continue

            h_mm = h_px / pixels_per_mm

            # Check if text contains statutory keywords
            is_statutory = any(
                k in text.lower()
                for k in ["mrp", "net", "qty", "mfd", "pkg", "exp", "batch", "rs", "₹", "unit", "price"]
            )

            measured_lines.append({
                "text": text,
                "height_px": round(h_px, 1),
                "height_mm": round(h_mm, 2),
                "is_statutory": is_statutory,
                "score": item.get("score", 0.0),
            })

        if not measured_lines:
            return {
                "calibrated": True,
                "status": "no_text_measured",
                "pixels_per_mm": pixels_per_mm,
                "pdp_band": pdp_band_key,
                "pdp_band_label": band_info["label"],
                "required_height_mm": required_height_mm,
                "borderline_threshold_mm": round(borderline_min_mm, 2),
                "measured_lines": [],
                "summary": "₹10 coin calibrated, but no measurable text boxes detected nearby.",
                "is_violation": False,
                "is_borderline": False,
            }

        # Prioritize statutory declaration lines if any found, else all lines
        statutory_lines = [l for l in measured_lines if l["is_statutory"]]
        target_lines = statutory_lines if statutory_lines else measured_lines

        # Critical line is the smallest declaration line
        critical_line = min(target_lines, key=lambda l: l["height_mm"])
        measured_h = critical_line["height_mm"]
        avg_h = sum(l["height_mm"] for l in target_lines) / len(target_lines)

        # Compliance Classification
        is_violation = False
        is_borderline = False

        if measured_h >= required_height_mm:
            status = "compliant"
            summary = (
                f"Compliant: Critical declaration text height is {measured_h:.2f} mm "
                f"(requires >= {required_height_mm:.1f} mm for PDP {band_info['label']})."
            )
        elif measured_h >= borderline_min_mm:
            status = "borderline"
            is_borderline = True
            summary = (
                f"Borderline: Critical declaration text height is {measured_h:.2f} mm, "
                f"which is within 12.5% margin of statutory minimum {required_height_mm:.1f} mm. "
                "Officer physical verification recommended."
            )
        else:
            status = "violation"
            is_violation = True
            summary = (
                f"Font Size Violation: Critical declaration text height is {measured_h:.2f} mm, "
                f"below statutory minimum {required_height_mm:.1f} mm under Rule 7 Table-I."
            )

        return {
            "calibrated": True,
            "status": status,
            "pixels_per_mm": round(pixels_per_mm, 2),
            "coin_diameter_px": coin_detection.get("measured_diameter_px"),
            "coin_eccentricity": coin_detection.get("eccentricity"),
            "tilt_angle_degrees": coin_detection.get("tilt_angle_degrees"),
            "pdp_band": pdp_band_key,
            "pdp_band_label": band_info["label"],
            "required_height_mm": required_height_mm,
            "borderline_threshold_mm": round(borderline_min_mm, 2),
            "critical_height_mm": round(measured_h, 2),
            "critical_text": critical_line["text"],
            "avg_height_mm": round(avg_h, 2),
            "is_violation": is_violation,
            "is_borderline": is_borderline,
            "summary": summary,
            "measured_lines": measured_lines[:15],  # top 15 lines
        }


# Singleton instance
font_calibration_service = FontCalibrationService()
