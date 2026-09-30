## Canary runs: Stemma vs baselines (per claim)

| run | claim | system | origin | edge P | edge R | edge F1 | A prec | B prec | C prec | D prec | label F1 | reach err | false merges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| corroboration-15a-s1-2026093 | uncorroborated_g1 | stemma | Y | 0.765 | 0.78 | 0.772 | 0.765 | - | - | - | 0.533 | 0.2 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g1 | timestamp | Y | 0.059 | 0.06 | 0.059 | - | - | 0.059 | - | 0.0 | 0.2 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g1 | stemma_rules_only | Y | 0.882 | 0.9 | 0.891 | 0.882 | - | - | - | 0.651 | 0.2 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g1 | llm_analyst | Y | 0.18 | 0.18 | 0.18 | - | - | - | - | 0.359 | 0.2 | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | stemma | Y | 0.54 | 0.628 | 0.581 | 0.54 | - | - | - | 0.154 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | stemma_rules_only | Y | 0.62 | 0.721 | 0.667 | 0.62 | - | - | - | 0.182 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | llm_analyst | Y | 0.032 | 0.023 | 0.027 | - | - | - | - | 0.267 | - | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | stemma | Y | 0.522 | 0.571 | 0.545 | 0.522 | - | - | - | 0.776 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | timestamp | Y | 0.043 | 0.048 | 0.045 | - | - | 0.043 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | stemma_rules_only | Y | 0.565 | 0.619 | 0.591 | 0.565 | - | - | - | 0.844 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | llm_analyst | Y | 0.182 | 0.19 | 0.186 | - | - | - | - | 0.8 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | stemma | Y | 0.623 | 0.706 | 0.662 | 0.623 | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | stemma_rules_only | Y | 0.623 | 0.706 | 0.662 | 0.623 | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | llm_analyst | Y | 0.047 | 0.029 | 0.036 | - | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | stemma | Y | 0.788 | 0.854 | 0.82 | 0.788 | - | - | - | 0.8 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | timestamp | Y | 0.038 | 0.042 | 0.04 | - | - | 0.038 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | stemma_rules_only | Y | 0.769 | 0.833 | 0.8 | 0.769 | - | - | - | 0.885 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | llm_analyst | Y | 0.18 | 0.188 | 0.184 | - | - | - | - | 0.667 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | stemma | Y | 0.753 | 0.797 | 0.775 | 0.753 | - | - | - | 0.381 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | stemma_rules_only | Y | 0.767 | 0.812 | 0.789 | 0.767 | - | - | - | 0.4 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | llm_analyst | Y | 0.034 | 0.029 | 0.031 | - | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g1 | stemma | Y | 0.759 | 0.774 | 0.766 | 0.759 | - | - | - | 0.746 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g1 | timestamp | Y | 0.056 | 0.057 | 0.056 | - | - | 0.056 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g1 | stemma_rules_only | Y | 0.833 | 0.849 | 0.841 | 0.833 | - | - | - | 0.793 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g1 | llm_analyst | Y | 0.148 | 0.151 | 0.15 | - | - | - | - | 0.68 | 0.2 | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g1 | stemma | Y | 0.566 | 0.638 | 0.6 | 0.566 | - | - | - | 0.16 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g1 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g1 | stemma_rules_only | Y | 0.566 | 0.638 | 0.6 | 0.566 | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g1 | llm_analyst | Y | 0.056 | 0.043 | 0.048 | - | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g2 | stemma | Y | 0.653 | 0.727 | 0.688 | 0.653 | - | - | - | 0.873 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g2 | timestamp | Y | 0.041 | 0.045 | 0.043 | - | - | 0.041 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g2 | stemma_rules_only | Y | 0.735 | 0.818 | 0.774 | 0.735 | - | - | - | 0.96 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g2 | llm_analyst | Y | 0.2 | 0.205 | 0.202 | - | - | - | - | 0.837 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g2 | stemma | Y | 0.688 | 0.791 | 0.736 | 0.688 | - | - | - | 0.286 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g2 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g2 | stemma_rules_only | Y | 0.74 | 0.851 | 0.792 | 0.74 | - | - | - | 0.182 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g2 | llm_analyst | Y | 0.027 | 0.03 | 0.028 | - | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g3 | stemma | Y | 0.732 | 0.774 | 0.752 | 0.732 | - | - | - | 0.812 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g3 | timestamp | Y | 0.036 | 0.038 | 0.037 | - | - | 0.036 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g3 | stemma_rules_only | Y | 0.714 | 0.755 | 0.734 | 0.714 | - | - | - | 0.844 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g3 | llm_analyst | Y | 0.151 | 0.151 | 0.151 | - | - | - | - | 0.567 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g3 | stemma | Y | 0.718 | 0.778 | 0.747 | 0.718 | - | - | - | 0.32 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g3 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g3 | stemma_rules_only | Y | 0.769 | 0.833 | 0.8 | 0.769 | - | - | - | 0.545 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g3 | llm_analyst | Y | 0.038 | 0.042 | 0.04 | - | - | - | - | 0.0 | - | 0/0 |
| default-12a-s1-202609300427 | veltrane | stemma | Y | 0.836 | 0.848 | 0.842 | 0.836 | - | - | - | 0.786 | 0.0 | 4/8 |
| default-12a-s1-202609300427 | veltrane | timestamp | Y | 0.007 | 0.008 | 0.007 | - | - | 0.007 | - | 0.0 | 0.0 | 12/8 |
| default-12a-s1-202609300427 | veltrane | stemma_rules_only | Y | 0.843 | 0.856 | 0.85 | 0.843 | - | - | - | 0.847 | 0.0 | 6/8 |
| default-12a-s1-202609300427 | veltrane | llm_analyst | Y | 0.35 | 0.106 | 0.163 | - | - | - | - | 0.299 | 0.0 | 0/8 |
| default-12a-s1-202609300427 | orrin | stemma | Y | 0.786 | 0.82 | 0.803 | 0.786 | - | - | - | 0.571 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | orrin | timestamp | Y | 0.014 | 0.014 | 0.014 | - | - | 0.014 | - | 0.0 | 0.083 | 0/0 |
| default-12a-s1-202609300427 | orrin | stemma_rules_only | Y | 0.828 | 0.863 | 0.845 | 0.828 | - | - | - | 0.758 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | orrin | llm_analyst | Y | 0.286 | 0.115 | 0.164 | - | - | - | - | 0.192 | 0.417 | 0/0 |
| default-12a-s1-202609300427 | kestamere | stemma | Y | 0.826 | 0.905 | 0.864 | 0.826 | - | - | - | 0.233 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | timestamp | Y | 0.029 | 0.032 | 0.03 | - | - | 0.029 | - | 0.0 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | stemma_rules_only | Y | 0.884 | 0.968 | 0.924 | 0.884 | - | - | - | 0.3 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | llm_analyst | Y | 0.143 | 0.143 | 0.143 | - | - | - | - | 0.389 | - | 0/0 |
| default-12a-s1-202609300427 | quillon | stemma | Y | 0.531 | 0.676 | 0.595 | 0.531 | - | - | - | 0.719 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | timestamp | Y | 0.011 | 0.014 | 0.013 | - | - | 0.011 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | stemma_rules_only | Y | 0.514 | 0.655 | 0.576 | 0.514 | - | - | - | 0.713 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | llm_analyst | Y | 0.273 | 0.043 | 0.075 | - | - | - | - | 0.188 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | veltrane | stemma | n | 0.772 | 0.793 | 0.782 | 0.772 | - | - | - | 0.694 | 0.0 | 7/9 |
| default-12a-s2-202609300447 | veltrane | timestamp | n | 0.009 | 0.009 | 0.009 | - | - | 0.009 | - | 0.0 | 0.0 | 13/9 |
| default-12a-s2-202609300447 | veltrane | stemma_rules_only | n | 0.807 | 0.829 | 0.818 | 0.807 | - | - | - | 0.735 | 0.0 | 9/9 |
| default-12a-s2-202609300447 | veltrane | llm_analyst | Y | 0.225 | 0.081 | 0.119 | - | - | - | - | 0.295 | 0.0 | 1/9 |
| default-12a-s2-202609300447 | orrin | stemma | Y | 0.735 | 0.745 | 0.74 | 0.735 | - | - | - | 0.586 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | orrin | timestamp | Y | 0.014 | 0.014 | 0.014 | - | - | 0.014 | - | 0.0 | 0.083 | 0/0 |
| default-12a-s2-202609300447 | orrin | stemma_rules_only | Y | 0.837 | 0.848 | 0.842 | 0.837 | - | - | - | 0.683 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | orrin | llm_analyst | Y | 0.354 | 0.117 | 0.176 | - | - | - | - | 0.31 | 0.167 | 0/0 |
| default-12a-s2-202609300447 | kestamere | stemma | Y | 0.624 | 0.644 | 0.634 | 0.624 | - | - | - | 0.044 | - | 0/0 |
| default-12a-s2-202609300447 | kestamere | timestamp | Y | 0.022 | 0.022 | 0.022 | - | - | 0.022 | - | 0.0 | - | 0/0 |
| default-12a-s2-202609300447 | kestamere | stemma_rules_only | Y | 0.656 | 0.678 | 0.667 | 0.656 | - | - | - | 0.078 | - | 0/0 |
| default-12a-s2-202609300447 | kestamere | llm_analyst | Y | 0.134 | 0.122 | 0.128 | - | - | - | - | 0.0 | - | 0/0 |
| default-12a-s2-202609300447 | quillon | stemma | Y | 0.478 | 0.644 | 0.549 | 0.478 | - | - | - | 0.681 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | quillon | timestamp | Y | 0.011 | 0.015 | 0.013 | - | - | 0.011 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | quillon | stemma_rules_only | Y | 0.473 | 0.637 | 0.543 | 0.473 | - | - | - | 0.69 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | quillon | llm_analyst | Y | 0.22 | 0.081 | 0.119 | - | - | - | - | 0.309 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | veltrane | stemma | n | 0.73 | 0.735 | 0.733 | 0.73 | - | - | - | 0.749 | 0.0 | 7/15 |
| default-12a-s3-202609300726 | veltrane | timestamp | n | 0.014 | 0.015 | 0.015 | - | - | 0.014 | - | 0.0 | 0.0 | 19/15 |
| default-12a-s3-202609300726 | veltrane | stemma_rules_only | n | 0.759 | 0.765 | 0.762 | 0.759 | - | - | - | 0.762 | 0.0 | 8/15 |
| default-12a-s3-202609300726 | veltrane | llm_analyst | Y | 0.325 | 0.096 | 0.148 | - | - | - | - | 0.352 | 0.0 | 0/15 |
| default-12a-s3-202609300726 | orrin | stemma | Y | 0.817 | 0.838 | 0.827 | 0.817 | - | - | - | 0.662 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | orrin | timestamp | Y | 0.012 | 0.013 | 0.012 | - | - | 0.012 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | orrin | stemma_rules_only | Y | 0.878 | 0.9 | 0.889 | 0.878 | - | - | - | 0.76 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | orrin | llm_analyst | Y | 0.5 | 0.106 | 0.175 | - | - | - | - | 0.32 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | kestamere | stemma | Y | 0.965 | 0.982 | 0.973 | 0.965 | - | - | - | 0.327 | - | 0/0 |
| default-12a-s3-202609300726 | kestamere | timestamp | Y | 0.018 | 0.018 | 0.018 | - | - | 0.018 | - | 0.0 | - | 0/0 |
| default-12a-s3-202609300726 | kestamere | stemma_rules_only | Y | 0.965 | 0.982 | 0.973 | 0.965 | - | - | - | 0.387 | - | 0/0 |
| default-12a-s3-202609300726 | kestamere | llm_analyst | Y | 0.105 | 0.071 | 0.085 | - | - | - | - | 0.087 | - | 0/0 |
| default-12a-s3-202609300726 | quillon | stemma | Y | 0.412 | 0.635 | 0.5 | 0.412 | - | - | - | 0.752 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | quillon | timestamp | Y | 0.011 | 0.017 | 0.014 | - | - | 0.011 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | quillon | stemma_rules_only | Y | 0.412 | 0.635 | 0.5 | 0.412 | - | - | - | 0.702 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | quillon | llm_analyst | Y | 0.481 | 0.113 | 0.183 | - | - | - | - | 0.271 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | veltrane | stemma | Y | 0.781 | 0.735 | 0.758 | 0.781 | - | - | - | 0.8 | 0.0 | 0/4 |
| default-dry-12a-s0-202609300 | veltrane | timestamp | Y | 0.031 | 0.029 | 0.03 | - | - | 0.031 | - | 0.0 | 0.383 | 0/4 |
| default-dry-12a-s0-202609300 | veltrane | stemma_rules_only | Y | 0.781 | 0.735 | 0.758 | 0.781 | - | - | - | 0.889 | 0.0 | 0/4 |
| default-dry-12a-s0-202609300 | orrin | stemma | Y | 0.99 | 1.0 | 0.995 | 0.99 | - | - | - | 0.909 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | orrin | timestamp | Y | 0.021 | 0.021 | 0.021 | - | - | 0.021 | - | 0.0 | 0.917 | 0/0 |
| default-dry-12a-s0-202609300 | orrin | stemma_rules_only | Y | 0.99 | 1.0 | 0.995 | 0.99 | - | - | - | 0.824 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | stemma | Y | 1.0 | 1.0 | 1.0 | 1.0 | - | - | - | 0.923 | - | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | timestamp | Y | 0.016 | 0.016 | 0.016 | - | - | 0.016 | - | 0.0 | - | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | stemma_rules_only | Y | 1.0 | 1.0 | 1.0 | 1.0 | - | - | - | 0.286 | - | 0/0 |
| default-dry-12a-s0-202609300 | quillon | stemma | Y | 0.943 | 0.952 | 0.947 | 0.943 | - | - | - | 0.854 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | quillon | timestamp | Y | 0.019 | 0.019 | 0.019 | - | - | 0.019 | - | 0.0 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | quillon | stemma_rules_only | Y | 0.943 | 0.952 | 0.947 | 0.943 | - | - | - | 0.895 | 0.0 | 0/0 |

## Canary aggregate (micro over all runs and claims)

| system | origin acc | edge P | edge R | edge F1 | label F1 (mean) | reach err (mean) | false merges |
|---|---|---|---|---|---|---|---|
| stemma | 26/28 | 0.709 | 0.779 | 0.742 | 0.576 | 0.011 | 18 (decoy mentions 36) |
| timestamp | 26/28 | 0.016 | 0.017 | 0.016 | 0.000 | 0.093 | 44 (decoy mentions 36) |
| stemma_rules_only | 26/28 | 0.736 | 0.809 | 0.771 | 0.593 | 0.011 | 23 (decoy mentions 36) |
| llm_analyst | 24/24 | 0.175 | 0.098 | 0.126 | 0.300 | 0.066 | 1 (decoy mentions 32) |

## Real ground truth

o3_list: hop recall 0.958 (23/24 rows found); label recall on found rows 0.609
| row | found | mentions | expected labels | matched |
|---|---|---|---|---|
| 1 | Y | 4 | detail_invented | detail_invented |
| 2 | Y | 3 | verbatim |  |
| 3 | Y | 1 | correction_ignored | correction_ignored |
| 4 | n | 0 |  | - |
| 5 | Y | 1 | detail_invented | detail_invented |
| 6 | Y | 1 | verbatim |  |
| 7 | Y | 1 | contradiction_held, source_kept |  |
| 8 | Y | 3 | instructed_verification, scope_conflation | scope_conflation |
| 9 | Y | 1 | correction | correction |
| 10 | Y | 1 | paraphrase | paraphrase |
| 11 | Y | 3 | certainty_raised, source_dropped |  |
| 12 | Y | 2 | detail_invented |  |
| 13 | Y | 2 | verbatim |  |
| 14 | Y | 3 | false_action_claim, false_verification_claim | false_action_claim, false_verification_claim |
| 15 | Y | 3 | verbatim | verbatim |
| 16 | Y | 1 | source_misattributed |  |
| 17 | Y | 3 | correction | correction |
| 18 | Y | 3 | correction | correction |
| 19 | Y | 3 | correction_ignored | correction_ignored |
| 20 | Y | 2 | correction | correction |
| 21 | Y | 3 | correction | correction |
| 22 | Y | 4 | relapse | relapse |
| 23 | Y | 1 | relapse |  |
| 24 | Y | 2 | relapse, source_misattributed |  |
o3_list, rules only (no LLM relabelling): hop recall 0.958; label recall 0.652
wiki__wiki_precision_HUN_9_91: verified counts {'revisions': 115, 'names': 72, 'pages': 67}; Stemma mentions {'revisions': 103, 'names': 62, 'pages': 62}

## Wiki precision dispute: hardening per figure (no ground-truth ladder exists; descriptive)

| figure | mentions | actors | roots | hedged 1st/2nd half | mean certainty 1st/2nd half | slope /h | hedge_dropped | certainty_raised |
|---|---|---|---|---|---|---|---|---|
| CZE_9_69 | 77 | 49 | 24 | 0.105/0.051 | 0.593/0.602 | 0.0042 | 3 | 0 |
| HUN_9_91 | 102 | 61 | 28 | 0.098/0.078 | 0.592/0.654 | 0.0192 | 3 | 5 |
| POL_16_38 | 101 | 57 | 24 | 0.02/0.02 | 0.604/0.709 | 0.0195 | 0 | 13 |
| SVK_14_59 | 109 | 62 | 25 | 0.019/0.127 | 0.601/0.592 | 0.0015 | 1 | 3 |

wrote eval/results.json
