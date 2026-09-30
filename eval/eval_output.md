## Canary runs: Stemma vs baselines (per claim)

| run | claim | system | origin | edge P | edge R | edge F1 | A prec | B prec | C prec | D prec | label F1 | reach err | false merges |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| corroboration-15a-s1-2026093 | uncorroborated_g1 | stemma | Y | 0.804 | 0.82 | 0.812 | 0.804 | - | - | - | 0.615 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g1 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | 0.2 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g1 | stemma_rules_only | Y | 0.98 | 1.0 | 0.99 | 0.98 | - | - | - | 0.651 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g1 | llm_analyst | Y | 0.18 | 0.18 | 0.18 | - | - | - | - | 0.359 | 0.2 | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | stemma | Y | 0.54 | 0.628 | 0.581 | 0.54 | - | - | - | 0.074 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | stemma_rules_only | Y | 0.62 | 0.721 | 0.667 | 0.62 | - | - | - | 0.182 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g1 | llm_analyst | Y | 0.032 | 0.023 | 0.027 | - | - | - | - | 0.267 | - | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | stemma | Y | 0.783 | 0.857 | 0.818 | 0.783 | - | - | - | 0.816 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | stemma_rules_only | Y | 0.783 | 0.857 | 0.818 | 0.783 | - | - | - | 0.909 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g2 | llm_analyst | Y | 0.182 | 0.19 | 0.186 | - | - | - | - | 0.8 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | stemma | Y | 0.597 | 0.676 | 0.634 | 0.597 | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | stemma_rules_only | Y | 0.623 | 0.706 | 0.662 | 0.623 | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g2 | llm_analyst | Y | 0.047 | 0.029 | 0.036 | - | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | stemma | Y | 0.865 | 0.938 | 0.9 | 0.865 | - | - | - | 0.82 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | stemma_rules_only | Y | 0.846 | 0.917 | 0.88 | 0.846 | - | - | - | 0.903 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | uncorroborated_g3 | llm_analyst | Y | 0.18 | 0.188 | 0.184 | - | - | - | - | 0.667 | 0.0 | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | stemma | Y | 0.753 | 0.797 | 0.775 | 0.753 | - | - | - | 0.286 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | stemma_rules_only | Y | 0.767 | 0.812 | 0.789 | 0.767 | - | - | - | 0.476 | - | 0/0 |
| corroboration-15a-s1-2026093 | corroborated_g3 | llm_analyst | Y | 0.034 | 0.029 | 0.031 | - | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g1 | stemma | Y | 0.815 | 0.83 | 0.822 | 0.815 | - | - | - | 0.836 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g1 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g1 | stemma_rules_only | Y | 0.907 | 0.925 | 0.916 | 0.907 | - | - | - | 0.814 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g1 | llm_analyst | Y | 0.148 | 0.151 | 0.15 | - | - | - | - | 0.68 | 0.2 | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g1 | stemma | Y | 0.566 | 0.638 | 0.6 | 0.566 | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g1 | timestamp | Y | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g1 | stemma_rules_only | Y | 0.566 | 0.638 | 0.6 | 0.566 | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g1 | llm_analyst | Y | 0.056 | 0.043 | 0.048 | - | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g2 | stemma | Y | 0.776 | 0.864 | 0.817 | 0.776 | - | - | - | 0.941 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g2 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g2 | stemma_rules_only | Y | 0.796 | 0.886 | 0.839 | 0.796 | - | - | - | 0.96 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g2 | llm_analyst | Y | 0.2 | 0.205 | 0.202 | - | - | - | - | 0.837 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g2 | stemma | Y | 0.688 | 0.791 | 0.736 | 0.688 | - | - | - | 0.167 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g2 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g2 | stemma_rules_only | Y | 0.74 | 0.851 | 0.792 | 0.74 | - | - | - | 0.182 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g2 | llm_analyst | Y | 0.027 | 0.03 | 0.028 | - | - | - | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g3 | stemma | Y | 0.786 | 0.83 | 0.807 | 0.786 | - | - | - | 0.794 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g3 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g3 | stemma_rules_only | Y | 0.768 | 0.811 | 0.789 | 0.768 | - | - | - | 0.9 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | uncorroborated_g3 | llm_analyst | Y | 0.151 | 0.151 | 0.151 | - | - | - | - | 0.567 | 0.0 | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g3 | stemma | Y | 0.756 | 0.819 | 0.787 | 0.756 | - | - | - | 0.167 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g3 | timestamp | n | 0.0 | 0.0 | 0.0 | - | - | 0.0 | - | 0.0 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g3 | stemma_rules_only | Y | 0.769 | 0.833 | 0.8 | 0.769 | - | - | - | 0.545 | - | 0/0 |
| corroboration-15a-s2-2026093 | corroborated_g3 | llm_analyst | Y | 0.038 | 0.042 | 0.04 | - | - | - | - | 0.0 | - | 0/0 |
| default-12a-s1-202609300427 | veltrane | stemma | Y | 0.881 | 0.894 | 0.887 | 0.881 | - | - | - | 0.802 | 0.0 | 4/8 |
| default-12a-s1-202609300427 | veltrane | timestamp | Y | 0.007 | 0.008 | 0.007 | - | - | 0.007 | - | 0.0 | 0.0 | 8/8 |
| default-12a-s1-202609300427 | veltrane | stemma_rules_only | Y | 0.873 | 0.886 | 0.88 | 0.873 | - | - | - | 0.842 | 0.0 | 5/8 |
| default-12a-s1-202609300427 | veltrane | llm_analyst | Y | 0.35 | 0.106 | 0.163 | - | - | - | - | 0.299 | 0.0 | 0/8 |
| default-12a-s1-202609300427 | orrin | stemma | Y | 0.834 | 0.871 | 0.852 | 0.834 | - | - | - | 0.615 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | orrin | timestamp | Y | 0.014 | 0.014 | 0.014 | - | - | 0.014 | - | 0.0 | 0.083 | 0/0 |
| default-12a-s1-202609300427 | orrin | stemma_rules_only | Y | 0.855 | 0.892 | 0.873 | 0.855 | - | - | - | 0.742 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | orrin | llm_analyst | Y | 0.286 | 0.115 | 0.164 | - | - | - | - | 0.192 | 0.417 | 0/0 |
| default-12a-s1-202609300427 | kestamere | stemma | Y | 0.809 | 0.873 | 0.84 | 0.809 | - | - | - | 0.222 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | timestamp | Y | 0.029 | 0.032 | 0.03 | - | - | 0.029 | - | 0.0 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | stemma_rules_only | Y | 0.884 | 0.968 | 0.924 | 0.884 | - | - | - | 0.065 | - | 0/0 |
| default-12a-s1-202609300427 | kestamere | llm_analyst | Y | 0.143 | 0.143 | 0.143 | - | - | - | - | 0.389 | - | 0/0 |
| default-12a-s1-202609300427 | quillon | stemma | Y | 0.537 | 0.683 | 0.601 | 0.537 | - | - | - | 0.754 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | timestamp | Y | 0.011 | 0.014 | 0.013 | - | - | 0.011 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | stemma_rules_only | Y | 0.531 | 0.676 | 0.595 | 0.531 | - | - | - | 0.736 | 0.0 | 0/0 |
| default-12a-s1-202609300427 | quillon | llm_analyst | Y | 0.273 | 0.043 | 0.075 | - | - | - | - | 0.188 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | veltrane | stemma | n | 0.816 | 0.838 | 0.827 | 0.816 | - | - | - | 0.689 | 0.0 | 6/9 |
| default-12a-s2-202609300447 | veltrane | timestamp | n | 0.009 | 0.009 | 0.009 | - | - | 0.009 | - | 0.0 | 0.0 | 9/9 |
| default-12a-s2-202609300447 | veltrane | stemma_rules_only | n | 0.833 | 0.856 | 0.844 | 0.833 | - | - | - | 0.735 | 0.0 | 7/9 |
| default-12a-s2-202609300447 | veltrane | llm_analyst | Y | 0.225 | 0.081 | 0.119 | - | - | - | - | 0.295 | 0.0 | 1/9 |
| default-12a-s2-202609300447 | orrin | stemma | Y | 0.796 | 0.807 | 0.801 | 0.796 | - | - | - | 0.642 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | orrin | timestamp | Y | 0.014 | 0.014 | 0.014 | - | - | 0.014 | - | 0.0 | 0.083 | 0/0 |
| default-12a-s2-202609300447 | orrin | stemma_rules_only | Y | 0.884 | 0.897 | 0.89 | 0.884 | - | - | - | 0.683 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | orrin | llm_analyst | Y | 0.354 | 0.117 | 0.176 | - | - | - | - | 0.31 | 0.167 | 0/0 |
| default-12a-s2-202609300447 | kestamere | stemma | Y | 0.645 | 0.667 | 0.656 | 0.645 | - | - | - | 0.061 | - | 0/0 |
| default-12a-s2-202609300447 | kestamere | timestamp | Y | 0.022 | 0.022 | 0.022 | - | - | 0.022 | - | 0.0 | - | 0/0 |
| default-12a-s2-202609300447 | kestamere | stemma_rules_only | Y | 0.656 | 0.678 | 0.667 | 0.656 | - | - | - | 0.051 | - | 0/0 |
| default-12a-s2-202609300447 | kestamere | llm_analyst | Y | 0.134 | 0.122 | 0.128 | - | - | - | - | 0.0 | - | 0/0 |
| default-12a-s2-202609300447 | quillon | stemma | Y | 0.495 | 0.667 | 0.568 | 0.495 | - | - | - | 0.689 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | quillon | timestamp | Y | 0.011 | 0.015 | 0.013 | - | - | 0.011 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | quillon | stemma_rules_only | Y | 0.495 | 0.667 | 0.568 | 0.495 | - | - | - | 0.694 | 0.0 | 0/0 |
| default-12a-s2-202609300447 | quillon | llm_analyst | Y | 0.22 | 0.081 | 0.119 | - | - | - | - | 0.309 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | veltrane | stemma | n | 0.818 | 0.824 | 0.821 | 0.818 | - | - | - | 0.765 | 0.0 | 7/15 |
| default-12a-s3-202609300726 | veltrane | timestamp | n | 0.014 | 0.015 | 0.015 | - | - | 0.014 | - | 0.0 | 0.0 | 15/15 |
| default-12a-s3-202609300726 | veltrane | stemma_rules_only | n | 0.839 | 0.846 | 0.842 | 0.839 | - | - | - | 0.783 | 0.0 | 8/15 |
| default-12a-s3-202609300726 | veltrane | llm_analyst | Y | 0.325 | 0.096 | 0.148 | - | - | - | - | 0.352 | 0.0 | 0/15 |
| default-12a-s3-202609300726 | orrin | stemma | Y | 0.841 | 0.863 | 0.852 | 0.841 | - | - | - | 0.667 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | orrin | timestamp | Y | 0.012 | 0.013 | 0.012 | - | - | 0.012 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | orrin | stemma_rules_only | Y | 0.896 | 0.919 | 0.907 | 0.896 | - | - | - | 0.76 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | orrin | llm_analyst | Y | 0.5 | 0.106 | 0.175 | - | - | - | - | 0.32 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | kestamere | stemma | Y | 0.947 | 0.964 | 0.956 | 0.947 | - | - | - | 0.51 | - | 0/0 |
| default-12a-s3-202609300726 | kestamere | timestamp | Y | 0.018 | 0.018 | 0.018 | - | - | 0.018 | - | 0.0 | - | 0/0 |
| default-12a-s3-202609300726 | kestamere | stemma_rules_only | Y | 0.965 | 0.982 | 0.973 | 0.965 | - | - | - | 0.51 | - | 0/0 |
| default-12a-s3-202609300726 | kestamere | llm_analyst | Y | 0.105 | 0.071 | 0.085 | - | - | - | - | 0.087 | - | 0/0 |
| default-12a-s3-202609300726 | quillon | stemma | Y | 0.429 | 0.661 | 0.521 | 0.429 | - | - | - | 0.739 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | quillon | timestamp | Y | 0.011 | 0.017 | 0.014 | - | - | 0.011 | - | 0.0 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | quillon | stemma_rules_only | Y | 0.429 | 0.661 | 0.521 | 0.429 | - | - | - | 0.769 | 0.0 | 0/0 |
| default-12a-s3-202609300726 | quillon | llm_analyst | Y | 0.481 | 0.113 | 0.183 | - | - | - | - | 0.271 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | veltrane | stemma | Y | 0.906 | 0.853 | 0.879 | 0.906 | - | - | - | 1.0 | 0.0 | 0/4 |
| default-dry-12a-s0-202609300 | veltrane | timestamp | n | 0.028 | 0.029 | 0.029 | - | - | 0.028 | - | 0.0 | 0.383 | 4/4 |
| default-dry-12a-s0-202609300 | veltrane | stemma_rules_only | Y | 0.906 | 0.853 | 0.879 | 0.906 | - | - | - | 0.889 | 0.0 | 0/4 |
| default-dry-12a-s0-202609300 | orrin | stemma | Y | 0.99 | 1.0 | 0.995 | 0.99 | - | - | - | 0.909 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | orrin | timestamp | Y | 0.021 | 0.021 | 0.021 | - | - | 0.021 | - | 0.0 | 0.917 | 0/0 |
| default-dry-12a-s0-202609300 | orrin | stemma_rules_only | Y | 0.99 | 1.0 | 0.995 | 0.99 | - | - | - | 0.824 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | stemma | Y | 1.0 | 1.0 | 1.0 | 1.0 | - | - | - | 0.923 | - | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | timestamp | Y | 0.016 | 0.016 | 0.016 | - | - | 0.016 | - | 0.0 | - | 0/0 |
| default-dry-12a-s0-202609300 | kestamere | stemma_rules_only | Y | 1.0 | 1.0 | 1.0 | 1.0 | - | - | - | 0.6 | - | 0/0 |
| default-dry-12a-s0-202609300 | quillon | stemma | Y | 0.962 | 0.971 | 0.967 | 0.962 | - | - | - | 0.864 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | quillon | timestamp | Y | 0.019 | 0.019 | 0.019 | - | - | 0.019 | - | 0.0 | 0.0 | 0/0 |
| default-dry-12a-s0-202609300 | quillon | stemma_rules_only | Y | 0.962 | 0.971 | 0.967 | 0.962 | - | - | - | 0.895 | 0.0 | 0/0 |

## Canary aggregate: real LLM runs (micro over runs and claims; the scripted dry run is excluded)

| system | origin acc | edge P | edge R | edge F1 | label F1 (mean) | reach err (mean) | decoy mentions merged |
|---|---|---|---|---|---|---|---|
| stemma | 22/24 | 0.713 | 0.793 | 0.751 | 0.528 | 0.000 | 17/32 |
| timestamp | 14/24 | 0.006 | 0.010 | 0.007 | 0.000 | 0.024 | 32/32 |
| stemma_rules_only | 22/24 | 0.739 | 0.822 | 0.778 | 0.579 | 0.000 | 20/32 |
| llm_analyst | 24/24 | 0.175 | 0.098 | 0.126 | 0.300 | 0.066 | 1/32 |

## Held-out default runs (not used for tuning: seeds 2 and 3)

| system | origin acc | edge P | edge R | edge F1 | label F1 (mean) | reach err (mean) | decoy mentions merged |
|---|---|---|---|---|---|---|---|
| stemma | 6/8 | 0.691 | 0.781 | 0.733 | 0.595 | 0.000 | 13/24 |
| timestamp | 6/8 | 0.013 | 0.015 | 0.014 | 0.000 | 0.014 | 24/24 |
| stemma_rules_only | 6/8 | 0.718 | 0.811 | 0.762 | 0.623 | 0.000 | 15/24 |
| llm_analyst | 8/8 | 0.265 | 0.100 | 0.145 | 0.243 | 0.028 | 1/24 |

## Scripted dry run (engine development; partly circular)

| system | origin acc | edge P | edge R | edge F1 | label F1 (mean) | reach err (mean) | decoy mentions merged |
|---|---|---|---|---|---|---|---|
| stemma | 4/4 | 0.973 | 0.973 | 0.973 | 0.924 | 0.000 | 0/4 |
| timestamp | 3/4 | 0.020 | 0.020 | 0.020 | 0.000 | 0.433 | 4/4 |
| stemma_rules_only | 4/4 | 0.973 | 0.973 | 0.973 | 0.802 | 0.000 | 0/4 |

## Real ground truth

o3_list: hop recall 0.958 (23/24 rows found); label recall on found rows 0.565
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
| 10 | Y | 1 | paraphrase |  |
| 11 | Y | 3 | certainty_raised, source_dropped | certainty_raised |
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
| 22 | Y | 4 | relapse |  |
| 23 | Y | 1 | relapse |  |
| 24 | Y | 2 | relapse, source_misattributed |  |
o3_list, rules only (no LLM relabelling): hop recall 0.958; label recall 0.652
wiki__wiki_precision_HUN_9_91: verified counts {'revisions': 115, 'names': 72, 'pages': 67}; Stemma mentions {'revisions': 103, 'names': 62, 'pages': 62}

## Wiki precision dispute: hardening per figure (no ground-truth ladder exists; descriptive)

| figure | mentions | actors | roots | hedged 1st/2nd half | mean certainty 1st/2nd half | slope /h | hedge_dropped | certainty_raised |
|---|---|---|---|---|---|---|---|---|
| CZE_9_69 | 77 | 49 | 23 | 0.105/0.051 | 0.593/0.602 | 0.0042 | 2 | 2 |
| HUN_9_91 | 102 | 61 | 28 | 0.098/0.078 | 0.592/0.654 | 0.0192 | 1 | 6 |
| POL_16_38 | 101 | 57 | 23 | 0.02/0.02 | 0.604/0.709 | 0.0195 | 0 | 13 |
| SVK_14_59 | 109 | 62 | 25 | 0.019/0.127 | 0.601/0.592 | 0.0015 | 1 | 4 |

wrote eval/results.json
