// Component library: name -> [component, default title]. Names match stemma/explorer/specs.py CATALOGUE.
import { StatTiles, Takeaway, Chart } from "stemma/components/basic";
import { ClaimTable, AgentProfile, MessageTable, Checks, Coverage } from "stemma/components/tables";
import { LineageTree } from "stemma/components/tree";
import { Swimlanes, ChangeStrip, HardeningLadder } from "stemma/components/lanes";
import { ReachMatrix, SourcesPanel, Corroboration, MarkerTrail } from "stemma/components/sources";

export const COMPONENTS = {
  stat_tiles: [StatTiles, null],
  takeaway: [Takeaway, "Takeaway"],
  claim_table: [ClaimTable, "Claims, ranked by interest"],
  agent_profile: [AgentProfile, "Actors across claims"],
  lineage_tree: [LineageTree, "Lineage tree"],
  swimlanes: [Swimlanes, "Who said it when"],
  reach_matrix: [ReachMatrix, "Did the correction reach everyone?"],
  hardening_ladder: [HardeningLadder, "Hardening ladder"],
  sources_panel: [SourcesPanel, "Where did it come from?"],
  corroboration: [Corroboration, "Independent origins"],
  change_strip: [ChangeStrip, "Changes over time"],
  marker_trail: [MarkerTrail, "Rare details and who carried them"],
  checks: [Checks, "Verification checks"],
  coverage: [Coverage, "What this trace cannot see"],
  message_table: [MessageTable, "Mentions"],
  chart: [Chart, "Chart"],
};
