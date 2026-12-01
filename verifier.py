from __future__ import annotations

from typing import Tuple

import cv2
import numpy as np
from skimage.metrics import structural_similarity as ssim


def _compute_orb_stats(img1: np.ndarray, img2: np.ndarray) -> Tuple[float, float, float, int, int]:
    """Return (distance_score, matched_ratio, inlier_ratio, num_good, num_inliers).

    - Uses ORB to detect/describe
    - BFMatcher KNN with Lowe's ratio test
    - RANSAC homography to estimate geometrically consistent inliers
    """
    orb = cv2.ORB_create(nfeatures=1500)
    kp1, des1 = orb.detectAndCompute(img1, None)
    kp2, des2 = orb.detectAndCompute(img2, None)

    if des1 is None or des2 is None or len(kp1) == 0 or len(kp2) == 0:
        return 0.0, 0.0, 0.0, 0, 0

    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
    knn = bf.knnMatch(des1, des2, k=2)

    good = []
    distances = []
    for m_n in knn:
        if len(m_n) < 2:
            continue
        m, n = m_n
        if m.distance < 0.75 * n.distance:
            good.append(m)
            distances.append(float(m.distance))

    if len(good) == 0:
        return 0.0, 0.0, 0.0, 0, 0

    distances_np = np.asarray(distances, dtype=np.float32)
    distance_score = 1.0 - float(np.clip(np.mean(distances_np) / 128.0, 0.0, 1.0))

    matched_ratio = float(min(len(good), max(len(kp1), len(kp2))) / max(max(len(kp1), len(kp2)), 1))

    # Geometric consistency via RANSAC
    pts1 = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    pts2 = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)

    H, mask = (None, None)
    num_inliers = 0
    if len(good) >= 8:
        H, mask = cv2.findHomography(pts1, pts2, cv2.RANSAC, ransacReprojThreshold=5.0)
        if mask is not None:
            num_inliers = int(mask.ravel().sum())

    inlier_ratio = float(num_inliers / max(len(good), 1)) if len(good) > 0 else 0.0

    return float(distance_score), float(matched_ratio), float(inlier_ratio), int(len(good)), int(num_inliers)


def _compute_ssim(img1: np.ndarray, img2: np.ndarray) -> float:
    try:
        s = ssim(img1, img2)
        return float(max(0.0, min(1.0, s)))
    except Exception:
        return 0.0


def verify_signature(
    reference_path: str,
    attempt_processed: np.ndarray,
    threshold: float = 0.80,
    *,
    min_good: int = 20,
    min_inlier_ratio: float = 0.20,
    min_match_ratio: float = 0.03,
) -> Tuple[bool, float, str]:
    ref_img = cv2.imread(reference_path, cv2.IMREAD_GRAYSCALE)
    if ref_img is None:
        raise FileNotFoundError(f"Reference image not found: {reference_path}")

    h1, w1 = ref_img.shape
    h2, w2 = attempt_processed.shape
    if (h1, w1) != (h2, w2):
        attempt_processed = cv2.resize(attempt_processed, (w1, h1), interpolation=cv2.INTER_NEAREST)

    dist_score, match_ratio, inlier_ratio, num_good, num_inliers = _compute_orb_stats(ref_img, attempt_processed)

    # ORB composite score prioritizes geometric consistency
    orb_score = float(0.55 * dist_score + 0.20 * match_ratio + 0.25 * inlier_ratio)

    # Only allow SSIM to influence score if we have sufficient geometric agreement
    ssim_score = _compute_ssim(ref_img, attempt_processed)
    use_ssim = inlier_ratio >= 0.30 and num_good >= 20
    combined = float(0.9 * orb_score + 0.1 * ssim_score) if use_ssim else orb_score

    # Hard gating with configurable limits
    if (num_good < min_good) or (inlier_ratio < min_inlier_ratio) or (match_ratio < min_match_ratio):
        is_genuine = False
        details = (
            f"Insufficient geometric match: good={num_good}, inliers={num_inliers}, "
            f"inlier_ratio={inlier_ratio:.2f}, match_ratio={match_ratio:.2f}. "
            f"ORB={orb_score:.2f}, SSIM={ssim_score:.2f}, Combined={combined:.2f}"
        )
        return is_genuine, combined, details

    is_genuine = combined >= threshold
    details = (
        f"good={num_good}, inliers={num_inliers}, match_ratio={match_ratio:.2f}, inlier_ratio={inlier_ratio:.2f}; "
        f"ORB={orb_score:.2f}, SSIM={ssim_score:.2f}, Combined={combined:.2f} (thr={threshold:.2f})"
    )

    return is_genuine, combined, details
