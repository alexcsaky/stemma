# Trace-all grouping variants on the four tuning swarms (orchard, clinic, harbour, library; read log; pooled)

Raw output of scripts/traceall_grouping_eval.py per variant (event-level table, then single-group items). See docs/design/TRACE_ALL_GROUPING.md.

## cons5

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.608 / 0.769 (494/812; 494/642) | 14.750 | 1 | 0.875 / 0.167 | 2/2 | 16 (16) | 0.369 / 0.570 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.728 / 0.710 (380/522; 380/535) | 7.000 | 3 | 0.650 / 0.173 | 2/2 | 6 (6) | 0.331 / 0.474 |
| library-wide-22a-s22-202610012038 | reads | 0.659 / 0.679 (459/696; 459/676) | 15.250 | 3 | 0.614 / 0.172 | 2/2 | 21 (20) | 0.313 / 0.504 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.622 / 0.786 (478/768; 478/608) | 12.625 | 2 | 0.872 / 0.306 | 2/2 | 15 (14) | 0.458 / 0.574 |
| **all** | reads | 0.647 / 0.736 (1811/2798; 1811/2461) | 12.833 | 9 | 0.725 / 0.198 | 8/8 | 58 (56) | 0.370 / 0.534 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.709 / 0.775 (117/165; 117/151) | 1.625 | 0 | 0.714 / 0.152 | 2/2 | 15 (13) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.686 / 0.675 (81/118; 81/120) | 1.500 | 0 | 0.846 / 0.611 | 2/2 | 4 (4) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.721 / 0.742 (132/183; 132/178) | 2.250 | 0 | 0.784 / 0.492 | 2/2 | 18 (14) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.727 / 0.624 (88/121; 88/141) | 0.875 | 0 | 0.833 / 0.238 | 2/2 | 13 (8) | no edges |
| **all** | reads | 0.712 / 0.708 (418/587; 418/590) | 1.458 | 0 | 0.794 / 0.382 | 8/8 | 50 (39) | no edges |

## v_nomove

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.601 / 0.815 (488/812; 488/599) | 14.750 | 1 | 0.875 / 0.164 | 2/2 | 16 (16) | 0.378 / 0.590 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.728 / 0.710 (380/522; 380/535) | 7.000 | 3 | 0.650 / 0.173 | 2/2 | 6 (6) | 0.331 / 0.474 |
| library-wide-22a-s22-202610012038 | reads | 0.662 / 0.685 (461/696; 461/673) | 16.250 | 3 | 0.614 / 0.169 | 2/2 | 22 (21) | 0.314 / 0.508 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.648 / 0.841 (498/768; 498/592) | 12.375 | 1 | 0.872 / 0.306 | 2/2 | 14 (13) | 0.515 / 0.627 |
| **all** | reads | 0.653 / 0.762 (1827/2798; 1827/2399) | 12.917 | 8 | 0.725 / 0.195 | 8/8 | 58 (56) | 0.387 / 0.554 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.715 / 0.776 (118/165; 118/152) | 1.875 | 0 | 0.714 / 0.143 | 2/2 | 15 (13) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.686 / 0.675 (81/118; 81/120) | 1.500 | 0 | 0.846 / 0.611 | 2/2 | 4 (4) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.721 / 0.746 (132/183; 132/177) | 2.750 | 0 | 0.784 / 0.468 | 2/2 | 19 (14) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.702 / 0.612 (85/121; 85/139) | 1.000 | 0 | 0.833 / 0.238 | 2/2 | 13 (8) | no edges |
| **all** | reads | 0.709 / 0.707 (416/587; 416/588) | 1.667 | 0 | 0.794 / 0.368 | 8/8 | 51 (39) | no edges |

## v_noatt

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.567 / 0.890 (460/812; 460/517) | 12.375 | 0 | 0.875 / 0.175 | 2/2 | 15 (15) | 0.397 / 0.610 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.718 / 0.709 (375/522; 375/529) | 7.000 | 3 | 0.650 / 0.173 | 2/2 | 6 (6) | 0.331 / 0.471 |
| library-wide-22a-s22-202610012038 | reads | 0.645 / 0.682 (449/696; 449/658) | 15.250 | 3 | 0.614 / 0.176 | 2/2 | 21 (20) | 0.299 / 0.498 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.598 / 0.852 (459/768; 459/539) | 11.375 | 1 | 0.846 / 0.311 | 2/2 | 14 (13) | 0.463 / 0.597 |
| **all** | reads | 0.623 / 0.777 (1743/2798; 1743/2243) | 11.625 | 7 | 0.719 / 0.202 | 8/8 | 56 (54) | 0.374 / 0.547 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.703 / 0.800 (116/165; 116/145) | 1.625 | 0 | 0.714 / 0.152 | 2/2 | 15 (13) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.678 / 0.684 (80/118; 80/117) | 1.500 | 0 | 0.846 / 0.611 | 2/2 | 4 (4) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.699 / 0.757 (128/183; 128/169) | 2.250 | 0 | 0.784 / 0.509 | 2/2 | 18 (14) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.727 / 0.652 (88/121; 88/135) | 0.750 | 0 | 0.833 / 0.238 | 2/2 | 13 (8) | no edges |
| **all** | reads | 0.702 / 0.728 (412/587; 412/566) | 1.417 | 0 | 0.794 / 0.388 | 8/8 | 50 (39) | no edges |

## v_att2

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.591 / 0.887 (480/812; 480/541) | 13.875 | 0 | 0.875 / 0.169 | 2/2 | 15 (15) | 0.403 / 0.622 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.724 / 0.709 (378/522; 378/533) | 7.000 | 3 | 0.650 / 0.173 | 2/2 | 6 (6) | 0.330 / 0.471 |
| library-wide-22a-s22-202610012038 | reads | 0.655 / 0.679 (456/696; 456/672) | 15.250 | 3 | 0.614 / 0.175 | 2/2 | 21 (20) | 0.313 / 0.501 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.611 / 0.838 (469/768; 469/560) | 11.250 | 1 | 0.872 / 0.312 | 2/2 | 15 (14) | 0.459 / 0.593 |
| **all** | reads | 0.637 / 0.773 (1783/2798; 1783/2306) | 12.083 | 7 | 0.725 / 0.200 | 8/8 | 57 (55) | 0.378 / 0.551 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.709 / 0.785 (117/165; 117/149) | 1.625 | 0 | 0.714 / 0.152 | 2/2 | 15 (13) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.686 / 0.681 (81/118; 81/119) | 1.500 | 0 | 0.846 / 0.611 | 2/2 | 4 (4) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.721 / 0.754 (132/183; 132/175) | 2.250 | 0 | 0.784 / 0.500 | 2/2 | 18 (14) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.727 / 0.652 (88/121; 88/135) | 0.875 | 0 | 0.833 / 0.238 | 2/2 | 13 (8) | no edges |
| **all** | reads | 0.712 / 0.723 (418/587; 418/578) | 1.458 | 0 | 0.794 / 0.385 | 8/8 | 50 (39) | no edges |

## v_att3

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.597 / 0.883 (485/812; 485/549) | 14.125 | 0 | 0.875 / 0.167 | 2/2 | 15 (15) | 0.402 / 0.621 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.728 / 0.710 (380/522; 380/535) | 7.000 | 3 | 0.650 / 0.173 | 2/2 | 6 (6) | 0.331 / 0.474 |
| library-wide-22a-s22-202610012038 | reads | 0.658 / 0.679 (458/696; 458/675) | 15.250 | 3 | 0.614 / 0.173 | 2/2 | 21 (20) | 0.314 / 0.503 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.617 / 0.836 (474/768; 474/567) | 11.625 | 1 | 0.872 / 0.309 | 2/2 | 15 (14) | 0.462 / 0.594 |
| **all** | reads | 0.642 / 0.773 (1797/2798; 1797/2326) | 12.292 | 7 | 0.725 / 0.198 | 8/8 | 57 (55) | 0.379 / 0.552 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.709 / 0.775 (117/165; 117/151) | 1.625 | 0 | 0.714 / 0.152 | 2/2 | 15 (13) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.686 / 0.675 (81/118; 81/120) | 1.500 | 0 | 0.846 / 0.611 | 2/2 | 4 (4) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.721 / 0.746 (132/183; 132/177) | 2.250 | 0 | 0.784 / 0.500 | 2/2 | 18 (14) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.727 / 0.638 (88/121; 88/138) | 0.875 | 0 | 0.833 / 0.238 | 2/2 | 13 (8) | no edges |
| **all** | reads | 0.712 / 0.713 (418/587; 418/586) | 1.458 | 0 | 0.794 / 0.385 | 8/8 | 50 (39) | no edges |

## v_nm2

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.584 / 0.819 (474/812; 474/579) | 14.500 | 1 | 0.875 / 0.167 | 2/2 | 16 (16) | 0.374 / 0.584 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.724 / 0.709 (378/522; 378/533) | 7.000 | 3 | 0.650 / 0.173 | 2/2 | 6 (6) | 0.330 / 0.471 |
| library-wide-22a-s22-202610012038 | reads | 0.658 / 0.685 (458/696; 458/669) | 16.250 | 3 | 0.614 / 0.172 | 2/2 | 22 (21) | 0.313 / 0.505 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.643 / 0.846 (494/768; 494/584) | 11.875 | 1 | 0.872 / 0.309 | 2/2 | 14 (13) | 0.511 / 0.623 |
| **all** | reads | 0.645 / 0.763 (1804/2798; 1804/2365) | 12.667 | 8 | 0.725 / 0.198 | 8/8 | 58 (56) | 0.385 / 0.550 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.715 / 0.787 (118/165; 118/150) | 1.750 | 0 | 0.714 / 0.143 | 2/2 | 15 (13) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.686 / 0.681 (81/118; 81/119) | 1.500 | 0 | 0.846 / 0.611 | 2/2 | 4 (4) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.721 / 0.759 (132/183; 132/174) | 2.750 | 0 | 0.784 / 0.475 | 2/2 | 19 (14) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.702 / 0.634 (85/121; 85/134) | 1.000 | 0 | 0.833 / 0.238 | 2/2 | 13 (8) | no edges |
| **all** | reads | 0.709 / 0.721 (416/587; 416/577) | 1.625 | 0 | 0.794 / 0.370 | 8/8 | 51 (39) | no edges |

## v_nm3

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.591 / 0.812 (480/812; 480/591) | 14.750 | 1 | 0.875 / 0.164 | 2/2 | 16 (16) | 0.374 / 0.583 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.728 / 0.710 (380/522; 380/535) | 7.000 | 3 | 0.650 / 0.173 | 2/2 | 6 (6) | 0.331 / 0.474 |
| library-wide-22a-s22-202610012038 | reads | 0.661 / 0.685 (460/696; 460/672) | 16.250 | 3 | 0.614 / 0.170 | 2/2 | 22 (21) | 0.314 / 0.507 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.646 / 0.845 (496/768; 496/587) | 12.375 | 1 | 0.872 / 0.309 | 2/2 | 14 (13) | 0.514 / 0.625 |
| **all** | reads | 0.649 / 0.761 (1816/2798; 1816/2385) | 12.917 | 8 | 0.725 / 0.196 | 8/8 | 58 (56) | 0.386 / 0.552 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.715 / 0.776 (118/165; 118/152) | 1.875 | 0 | 0.714 / 0.143 | 2/2 | 15 (13) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.686 / 0.675 (81/118; 81/120) | 1.500 | 0 | 0.846 / 0.611 | 2/2 | 4 (4) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.721 / 0.750 (132/183; 132/176) | 2.750 | 0 | 0.784 / 0.475 | 2/2 | 19 (14) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.702 / 0.625 (85/121; 85/136) | 1.000 | 0 | 0.833 / 0.238 | 2/2 | 13 (8) | no edges |
| **all** | reads | 0.709 / 0.712 (416/587; 416/584) | 1.667 | 0 | 0.794 / 0.370 | 8/8 | 51 (39) | no edges |

## v_nmns

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.538 / 0.818 (437/812; 437/534) | 14.125 | 1 | 0.833 / 0.115 | 1/2 | 21 (21) | 0.336 / 0.555 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.728 / 0.710 (380/522; 380/535) | 7.000 | 3 | 0.650 / 0.173 | 2/2 | 6 (6) | 0.331 / 0.474 |
| library-wide-22a-s22-202610012038 | reads | 0.634 / 0.687 (441/696; 441/642) | 21.750 | 3 | 0.600 / 0.176 | 2/2 | 32 (30) | 0.288 / 0.491 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.549 / 0.844 (422/768; 422/500) | 12.875 | 1 | 0.846 / 0.317 | 2/2 | 22 (21) | 0.405 / 0.554 |
| **all** | reads | 0.600 / 0.760 (1680/2798; 1680/2211) | 13.792 | 8 | 0.706 / 0.182 | 7/8 | 81 (78) | 0.340 / 0.520 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.648 / 0.787 (107/165; 107/136) | 1.750 | 0 | 0.714 / 0.096 | 1/2 | 20 (16) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.686 / 0.675 (81/118; 81/120) | 1.500 | 0 | 0.846 / 0.611 | 2/2 | 4 (4) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.683 / 0.772 (125/183; 125/162) | 4.250 | 0 | 0.757 / 0.491 | 2/2 | 29 (18) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.711 / 0.662 (86/121; 86/130) | 1.000 | 0 | 0.833 / 0.238 | 2/2 | 21 (13) | no edges |
| **all** | reads | 0.680 / 0.728 (399/587; 399/548) | 1.875 | 0 | 0.778 / 0.331 | 7/8 | 74 (51) | no edges |

## v_nmnj

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.601 / 0.815 (488/812; 488/599) | 14.750 | 1 | 0.875 / 0.164 | 2/2 | 16 (16) | 0.378 / 0.590 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.715 / 0.717 (373/522; 373/520) | 8.750 | 3 | 0.650 / 0.173 | 2/2 | 8 (8) | 0.320 / 0.473 |
| library-wide-22a-s22-202610012038 | reads | 0.661 / 0.685 (460/696; 460/672) | 17.250 | 3 | 0.614 / 0.170 | 2/2 | 23 (22) | 0.310 / 0.507 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.630 / 0.830 (484/768; 484/583) | 15.625 | 1 | 0.872 / 0.306 | 2/2 | 19 (18) | 0.497 / 0.608 |
| **all** | reads | 0.645 / 0.760 (1805/2798; 1805/2374) | 14.458 | 8 | 0.725 / 0.196 | 8/8 | 66 (64) | 0.379 / 0.549 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.715 / 0.776 (118/165; 118/152) | 1.875 | 0 | 0.714 / 0.143 | 2/2 | 15 (13) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.661 / 0.672 (78/118; 78/116) | 2.250 | 0 | 0.846 / 0.611 | 2/2 | 6 (6) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.721 / 0.746 (132/183; 132/177) | 3.000 | 0 | 0.784 / 0.468 | 2/2 | 20 (15) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.702 / 0.616 (85/121; 85/138) | 1.375 | 0 | 0.833 / 0.238 | 2/2 | 17 (12) | no edges |
| **all** | reads | 0.704 / 0.708 (413/587; 413/583) | 1.958 | 0 | 0.794 / 0.368 | 8/8 | 58 (46) | no edges |

## wide_base4

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.663 / 0.864 (538/812; 538/623) | 26.500 | 0 | 0.833 / 0.175 | 1/2 | 38 (38) | 0.467 / 0.652 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.831 / 0.856 (434/522; 434/507) | 17.000 | 0 | 0.750 / 0.165 | 2/2 | 22 (21) | 0.535 / 0.699 |
| library-wide-22a-s22-202610012038 | reads | 0.704 / 0.667 (490/696; 490/735) | 43.500 | 3 | 0.714 / 0.333 | 2/2 | 62 (59) | 0.298 / 0.518 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.732 / 0.814 (562/768; 562/690) | 23.125 | 2 | 0.923 / 0.590 | 2/2 | 36 (34) | 0.513 / 0.650 |
| **all** | reads | 0.723 / 0.792 (2024/2798; 2024/2555) | 26.625 | 5 | 0.791 / 0.291 | 7/8 | 158 (152) | 0.447 / 0.624 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.794 / 0.708 (131/165; 131/185) | 3.500 | 0 | 0.857 / 0.167 | 1/2 | 38 (29) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.831 / 0.628 (98/118; 98/156) | 3.250 | 0 | 0.846 / 0.423 | 2/2 | 22 (16) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.787 / 0.731 (144/183; 144/197) | 8.250 | 0 | 0.865 / 0.525 | 2/2 | 60 (48) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.777 / 0.618 (94/121; 94/152) | 1.625 | 1 | 0.833 / 0.714 | 2/2 | 35 (24) | no edges |
| **all** | reads | 0.796 / 0.677 (467/587; 467/690) | 3.625 | 1 | 0.857 / 0.415 | 7/8 | 155 (117) | no edges |

## ask

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.771 / 0.834 (626/812; 626/751) | 18.500 | 0 | 0.917 / 0.355 | 2/2 | 19 (19) | 0.569 / 0.672 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.887 / 0.857 (463/522; 463/540) | 11.000 | 0 | 0.850 / 0.162 | 2/2 | 11 (11) | 0.621 / 0.735 |
| library-wide-22a-s22-202610012038 | reads | 0.723 / 0.717 (503/696; 503/702) | 30.500 | 1 | 0.757 / 0.314 | 2/2 | 35 (33) | 0.362 / 0.569 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.764 / 0.830 (587/768; 587/707) | 17.750 | 1 | 0.949 / 0.569 | 2/2 | 20 (18) | 0.572 / 0.677 |
| **all** | reads | 0.779 / 0.807 (2179/2798; 2179/2700) | 19.000 | 2 | 0.843 / 0.322 | 8/8 | 85 (81) | 0.527 / 0.659 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.879 / 0.644 (145/165; 145/225) | 2.875 | 0 | 0.857 / 0.500 | 2/2 | 19 (15) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.907 / 0.633 (107/118; 107/169) | 1.750 | 0 | 0.923 / 0.429 | 2/2 | 11 (7) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.842 / 0.706 (154/183; 154/218) | 9.000 | 0 | 0.892 / 0.471 | 2/2 | 34 (29) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.760 / 0.586 (92/121; 92/157) | 1.750 | 1 | 0.833 / 0.714 | 2/2 | 20 (14) | no edges |
| **all** | reads | 0.848 / 0.648 (498/587; 498/769) | 3.333 | 1 | 0.889 / 0.479 | 8/8 | 84 (65) | no edges |

## ask15

| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.766 / 0.835 (622/812; 622/745) | 18.625 | 0 | 0.917 / 0.355 | 2/2 | 19 (19) | 0.559 / 0.668 |
| harbour-mixed-14a-s21-202610012038 | reads | 0.887 / 0.857 (463/522; 463/540) | 11.000 | 0 | 0.850 / 0.162 | 2/2 | 11 (11) | 0.621 / 0.735 |
| library-wide-22a-s22-202610012038 | reads | 0.723 / 0.717 (503/696; 503/702) | 28.500 | 1 | 0.729 / 0.323 | 2/2 | 33 (31) | 0.362 / 0.569 |
| orchard-traceall-16a-s41-202610021444 | reads | 0.777 / 0.831 (597/768; 597/718) | 15.625 | 1 | 0.949 / 0.569 | 2/2 | 17 (15) | 0.587 / 0.686 |
| **all** | reads | 0.781 / 0.808 (2185/2798; 2185/2705) | 18.000 | 2 | 0.830 / 0.326 | 8/8 | 80 (76) | 0.528 / 0.660 |
| swarm | read log | claims: completeness / purity (items) | fragments per claim | merged claim pairs | decoys: completeness / purity | decoys split from their claim | spurious claims (with key items) | parents strict F1 / lenient F1 (best claims) |
|---|---|---|---|---|---|---|---|---|
| clinic-traceall-18a-s42-202610021444 | reads | 0.879 / 0.650 (145/165; 145/223) | 2.750 | 0 | 0.857 / 0.500 | 2/2 | 19 (15) | no edges |
| harbour-mixed-14a-s21-202610012038 | reads | 0.907 / 0.633 (107/118; 107/169) | 1.750 | 0 | 0.923 / 0.429 | 2/2 | 11 (7) | no edges |
| library-wide-22a-s22-202610012038 | reads | 0.842 / 0.706 (154/183; 154/218) | 9.000 | 0 | 0.892 / 0.508 | 2/2 | 32 (27) | no edges |
| orchard-traceall-16a-s41-202610021444 | reads | 0.818 / 0.604 (99/121; 99/164) | 1.625 | 1 | 0.833 / 0.714 | 2/2 | 17 (12) | no edges |
| **all** | reads | 0.860 / 0.652 (505/587; 505/774) | 3.250 | 1 | 0.889 / 0.500 | 8/8 | 79 (61) | no edges |
