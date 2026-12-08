-- colors.lua — Unified Ergonomic Dark palette for Hyprland
-- Theme: Unified Ergonomic Dark

---------------------------------
---- ERGONOMIC DARK PALETTE -----
---------------------------------
-- background      = #0C0E12
-- surface         = #12151B
-- foreground      = #D8DEE9
-- text_muted      = #7E8696
-- active_border   = #689982  (desaturated pine green)
-- inactive_border = #2A303C  (neutral dark slate)
-- entry_border    = #5C6578
-- check / ok      = #528F5E
-- fail / error    = #CF727A
-- warn / pinned   = #DFC484  (desaturated warm amber)

---------------------------------
---- HYPRLAND COLOR CONFIG -----
---------------------------------

-- Border colors
hl.config({
	general = {
		col = {
			active_border = "rgba(689982FF)",
			inactive_border = "rgba(2A303CFF)",
		},
	},

	-- Background color
	misc = {
		background_color = "rgba(0C0E12FF)",
	},
})

-- Plugin colors (hyprbars)
-- hl.config({
--     plugin = {
--         hyprbars = {
--             -- Font matching kitty
--             bar_text_font = "CaskaydiaCove Nerd Font, Rubik, Geist, AR One Sans, Inter, Roboto, sans-serif",
--             bar_height = 30,
--             bar_padding = 10,
--             bar_button_padding = 5,
--             bar_precedence_over_border = true,
--             bar_part_of_window = true,
--
--             -- Colors matched to kitty theme
--             bar_color = "rgba(000000FF)",           -- kitty background
--             col = {
--                 text = "rgba(C5C9C7FF)",            -- kitty foreground
--             },
--
--             -- Buttons using accent color (kitty active_border)
--             hyprbars_button = {
--                 { color = "rgb(82edde)", size = 13, icon = "󰖭", on_click = "hyprctl dispatch killactive" },
--                 { color = "rgb(82edde)", size = 13, icon = "󰖯", on_click = "hyprctl dispatch fullscreen 1" },
--                 { color = "rgb(82edde)", size = 13, icon = "󰖰", on_click = "hyprctl dispatch movetoworkspacesilent special" },
--             },
--         },
--     },
-- })

-- Pinned window border (desaturated warm amber)
hl.window_rule({
	name = "pinned-window-border",
	match = { pin = true },
	border_color = { colors = { "rgba(DFC484CC)", "rgba(DFC48488)" } },
})
