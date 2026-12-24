/** landsim's viewer colours. A label or layer named here has these whatever its file says, so that all runs look alike. */
export const SEA = "#8bbcdc", LAND = "#e8e5dd";
export const KINDS: Record<string, string> = {
  None: LAND, Fen: "#6fae8f", "Raised bog": "#b0577a", "Blanket bog": "#7d5a8c", Carr: "#3f6b3a", Marsh: "#a7c957", Saltmarsh: "#d4a373",
};
export const LAYERS: Record<string, string> = { peat_depth: "peat", peat_bog: "peat", peat_fen: "peat", water_table: "viridis" };

export const RAMPS: Record<string, string[]> = {
  heat: ["#fbf3c4", "#f5c56b", "#e5823f", "#bd3f35", "#6d1d3a"], rain: ["#f1f3e4", "#b5dbd3", "#62aec2", "#2f72a8", "#1f3a78"], wet: ["#efeeda", "#a9d3c3", "#4f9fb0", "#215f8b", "#14305e"],
  dry: ["#f6f1d6", "#e3c77c", "#c08f45", "#85572f", "#4b2e23"], sun: ["#f7f2df", "#f7d774", "#ee9c3c", "#b84a2f"], balance: ["#7e421e", "#d9a766", "#ecece6", "#7db4c9", "#1b5686"],
  height: ["#8aa67c", "#c3c98d", "#dcc48a", "#b48a62", "#8a6a5a", "#f0ece6"], steep: ["#f4f1e6", "#cdbb9a", "#8d7a6e", "#3e3a45"], soil: ["#efe4c8", "#c69c6a", "#7d5233", "#3d2619"],
  wind: ["#f1efe6", "#cfd6da", "#8fa3b8", "#5b5f91", "#3a2352"],
  burn: ["#ece8d8", "#e8a15a", "#b8432f", "#5a1a20", "#1d1210"], after: ["#1d1210", "#7d3524", "#d08d4e", "#dcd3a0", "#a9bd93"],
  peat: [LAND, "#c9a98a", "#8f6d52", "#6e5442", "#3b2a22"], viridis: ["#440154", "#3b528b", "#21918c", "#5ec962", "#fde725"],
  lime: ["#a03c5c", "#dfb9ab", "#f2efdf", "#8fb0a0", "#2f6f7c"], green: ["#ece8d0", "#b7cc8a", "#5f9f5a", "#1f6a45", "#0d3b30"],
};
