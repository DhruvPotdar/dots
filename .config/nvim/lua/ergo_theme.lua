local M = {}

local palettes = {
	dark = {
		canvas = "#080A0D",
		base = "#0C0E12",
		surface = "#12151B",
		raised = "#181C24",
		hover = "#1F242E",
		line = "#13161D",
		selection = "#242B38",
		border_subtle = "#2A303C",
		border_ui = "#5C6578",
		accent = "#689982",
		fg = "#D8DEE9",
		fg_sec = "#A7AFBE",
		fg_muted = "#7E8696",
		cursor = "#E6EAF2",
		red = "#CF727A",
		red_bright = "#E0868E",
		green = "#528F5E",
		yellow = "#CEB06C",
		yellow_bright = "#DFC484",
		orange = "#D49070",
		slate = "#B8A990",
		purple = "#A994C7",
		search_bg = "#362E1E",
	},
	light = {
		canvas = "#EAEBE6",
		base = "#F6F6F2",
		surface = "#EEEEE9",
		raised = "#E4E5DF",
		hover = "#DADBD4",
		line = "#ECECE6",
		selection = "#D6E0DC",
		border_subtle = "#C6C8C0",
		border_ui = "#7D828C",
		accent = "#2E6B62",
		fg = "#262A33",
		fg_sec = "#4D5463",
		fg_muted = "#626978",
		cursor = "#1D2028",
		red = "#B5444E",
		red_bright = "#9E343E",
		green = "#367040",
		yellow = "#7F6018",
		yellow_bright = "#6B5012",
		orange = "#9C512E",
		slate = "#4F5C6E",
		purple = "#7353A6",
		search_bg = "#EFE3BE",
	},
}

M.palettes = palettes
M.mode = "dark"

function M.palette(mode)
	return palettes[mode or M.mode] or palettes.dark
end

local function define_commands()
	vim.api.nvim_create_user_command("ErgoDark", function()
		M.setup("dark", { transparent = true })
	end, { desc = "Enable Ergo Dark colorscheme" })

	vim.api.nvim_create_user_command("ErgoLight", function()
		M.setup("light", { transparent = false })
	end, { desc = "Enable Ergo Light colorscheme" })
end

function M.setup(mode, opts)
	mode = (mode == "light") and "light" or "dark"
	opts = opts or {}
	M.mode = mode

	local p = M.palette(mode)
	local transparent = (mode ~= "light") and (opts.transparent ~= false)
	local bg = transparent and "none" or p.base
	local float_bg = transparent and "none" or p.surface

	vim.cmd("highlight clear")
	if vim.fn.exists("syntax_on") == 1 then
		vim.cmd("syntax reset")
	end

	vim.o.termguicolors = true
	vim.o.background = mode

	local groups = {
		-- Core UI
		Normal = { fg = p.fg, bg = bg },
		NormalNC = { fg = p.fg, bg = bg },
		SignColumn = { fg = p.fg_muted, bg = bg },
		FoldColumn = { fg = p.fg_muted, bg = bg },
		NormalFloat = { fg = p.fg, bg = float_bg },
		FloatBorder = { fg = p.border_ui, bg = float_bg },
		FloatTitle = { fg = p.accent, bg = float_bg, bold = true },
		WinSeparator = { fg = p.border_subtle, bg = bg },
		VertSplit = { fg = p.border_subtle, bg = bg },
		LineNr = { fg = p.border_ui, bg = bg },
		CursorLineNr = { fg = p.accent, bg = bg, bold = true },
		StatusLine = { fg = p.fg, bg = bg },
		StatusLineNC = { fg = p.fg_muted, bg = bg },
		EndOfBuffer = { fg = p.border_subtle, bg = bg },
		NonText = { fg = p.border_subtle },

		-- Cursor, selection, search
		Cursor = { fg = p.base, bg = p.cursor },
		CursorLine = { bg = p.line },
		CursorColumn = { bg = p.line },
		Visual = { bg = p.selection },
		VisualNOS = { bg = p.selection },
		Search = { bg = p.search_bg, fg = p.yellow_bright },
		IncSearch = { bg = p.yellow, fg = p.base, bold = true },
		CurSearch = { bg = p.yellow, fg = p.base, bold = true },
		MatchParen = { fg = p.yellow_bright, bg = p.selection, bold = true },

		-- Completion & popup menus
		Pmenu = { fg = p.fg, bg = float_bg },
		PmenuSel = { bg = p.selection, fg = p.fg },
		PmenuSbar = { bg = float_bg },
		PmenuThumb = { bg = p.border_subtle },

		BlinkCmpMenu = { fg = p.fg, bg = float_bg },
		BlinkCmpMenuBorder = { link = "FloatBorder" },
		BlinkCmpMenuSelection = { bg = p.selection, fg = p.fg },
		BlinkCmpMenuMatch = { fg = p.yellow_bright, bold = true },
		BlinkCmpDoc = { fg = p.fg, bg = float_bg },
		BlinkCmpDocBorder = { link = "FloatBorder" },
		BlinkCmpKind = { fg = p.accent, bg = float_bg },
		BlinkCmpGhostText = { fg = p.fg_muted, bg = "none" },

		-- Noice
		NoiceCmdlinePopup = { fg = p.fg, bg = float_bg },
		NoiceCmdlinePopupBorder = { link = "FloatBorder" },
		NoicePopup = { fg = p.fg, bg = float_bg },
		NoicePopupBorder = { link = "FloatBorder" },
		NoiceCmdlineIcon = { fg = p.accent },
		NoiceCmdlineIconSearch = { fg = p.yellow_bright },

		-- Snacks
		SnacksInputNormal = { fg = p.fg, bg = float_bg },
		SnacksInputBorder = { link = "FloatBorder" },
		SnacksInputTitle = { fg = p.accent, bold = true },
		SnacksInputIcon = { fg = p.accent },
		SnacksBackdrop = { bg = p.canvas, blend = 30 },

		-- FzfLua
		FzfLuaBorder = { link = "FloatBorder" },
		FzfLuaFzfBorder = { link = "FloatBorder" },
		FzfLuaPreviewBorder = { link = "FloatBorder" },
		FzfLuaHelpBorder = { link = "FloatBorder" },

		-- GitSigns
		GitSignsAdd = { fg = p.green, bg = bg },
		GitSignsChange = { fg = p.yellow, bg = bg },
		GitSignsDelete = { fg = p.red, bg = bg },
		GitSignsAddLn = { bg = bg },
		GitSignsChangeLn = { bg = bg },
		GitSignsDeleteLn = { bg = bg },
		GitSignsAddNr = { fg = p.green, bg = bg },
		GitSignsChangeNr = { fg = p.yellow, bg = bg },
		GitSignsDeleteNr = { fg = p.red, bg = bg },

		-- Level 0: punctuation & operators
		Operator = { fg = p.fg_sec },
		Delimiter = { fg = p.fg_sec },
		["@operator"] = { fg = p.fg_sec },
		["@punctuation.delimiter"] = { fg = p.fg_sec },
		["@punctuation.bracket"] = { fg = p.fg_sec },
		["@punctuation.special"] = { fg = p.fg_sec },

		-- Level 1: structure, keywords, types, functions, identifiers
		Keyword = { fg = p.purple },
		Statement = { fg = p.purple },
		Conditional = { fg = p.purple },
		Repeat = { fg = p.purple },
		Exception = { fg = p.purple },
		Include = { fg = p.purple },
		PreProc = { fg = p.purple },
		["@keyword"] = { fg = p.purple },
		["@keyword.function"] = { fg = p.purple },
		["@keyword.return"] = { fg = p.purple },
		["@keyword.operator"] = { fg = p.purple },
		["@keyword.conditional"] = { fg = p.purple },
		["@keyword.repeat"] = { fg = p.purple },
		["@keyword.import"] = { fg = p.purple },
		["@keyword.exception"] = { fg = p.purple },

		Type = { fg = p.accent },
		Structure = { fg = p.accent },
		StorageClass = { fg = p.accent },
		Typedef = { fg = p.accent },
		["@type"] = { fg = p.accent },
		["@type.builtin"] = { fg = p.accent },
		["@type.definition"] = { fg = p.accent },
		["@lsp.type.type"] = { fg = p.accent },
		["@lsp.type.struct"] = { fg = p.accent },
		["@lsp.type.class"] = { fg = p.accent },
		["@lsp.type.interface"] = { fg = p.accent },
		["@lsp.type.enum"] = { fg = p.accent },

		Function = { fg = p.yellow_bright },
		["@function"] = { fg = p.yellow_bright },
		["@function.builtin"] = { fg = p.yellow_bright },
		["@function.call"] = { fg = p.yellow_bright },
		["@function.macro"] = { fg = p.yellow_bright },
		["@function.method"] = { fg = p.yellow_bright },
		["@function.method.call"] = { fg = p.yellow_bright },
		["@method"] = { fg = p.yellow_bright },
		["@method.call"] = { fg = p.yellow_bright },
		["@lsp.type.function"] = { fg = p.yellow_bright },
		["@lsp.type.method"] = { fg = p.yellow_bright },

		Identifier = { fg = p.fg },
		["@variable"] = { fg = p.fg },
		["@variable.builtin"] = { fg = p.fg },
		["@lsp.type.variable"] = { fg = p.fg },

		["@variable.parameter"] = { fg = p.fg_sec },
		["@variable.member"] = { fg = p.fg_sec },
		["@property"] = { fg = p.fg_sec },
		["@field"] = { fg = p.fg_sec },
		["@lsp.type.parameter"] = { fg = p.fg_sec },
		["@lsp.type.property"] = { fg = p.fg_sec },

		-- Level 2: literals
		String = { fg = p.green },
		Character = { fg = p.green },
		["@string"] = { fg = p.green },
		["@string.escape"] = { fg = p.green },
		["@string.regex"] = { fg = p.green },
		["@string.special"] = { fg = p.green },
		["@character"] = { fg = p.green },

		Number = { fg = p.orange },
		Float = { fg = p.orange },
		Boolean = { fg = p.orange },
		Constant = { fg = p.orange },
		["@number"] = { fg = p.orange },
		["@number.float"] = { fg = p.orange },
		["@boolean"] = { fg = p.orange },
		["@constant"] = { fg = p.orange },
		["@constant.builtin"] = { fg = p.orange },
		["@constant.macro"] = { fg = p.orange },

		-- Level 3: comments
		Comment = { fg = p.fg_muted, italic = true },
		SpecialComment = { fg = p.fg_muted, italic = true },
		["@comment"] = { fg = p.fg_muted, italic = true },
		["@comment.documentation"] = { fg = p.fg_muted, italic = true },

		-- Level 4: diagnostics & attention
		DiagnosticError = { fg = p.red_bright },
		DiagnosticWarn = { fg = p.yellow_bright },
		DiagnosticInfo = { fg = p.accent },
		DiagnosticHint = { fg = p.purple },
		DiagnosticSignError = { fg = p.red_bright, bg = bg },
		DiagnosticSignWarn = { fg = p.yellow_bright, bg = bg },
		DiagnosticSignInfo = { fg = p.accent, bg = bg },
		DiagnosticSignHint = { fg = p.purple, bg = bg },
		DiagnosticUnderlineError = { undercurl = true, sp = p.red_bright },
		DiagnosticUnderlineWarn = { undercurl = true, sp = p.yellow_bright },
		Todo = { fg = p.yellow_bright, bold = true },
		["@comment.todo"] = { fg = p.yellow_bright, bold = true },

		-- Supporting UI groups
		LspInlayHint = { fg = p.fg_muted, bg = bg, italic = true },
		Special = { fg = p.slate },
		Title = { fg = p.accent, bold = true },
		Directory = { fg = p.accent },
		ErrorMsg = { fg = p.red_bright, bold = true },
		WarningMsg = { fg = p.yellow_bright, bold = true },
		MoreMsg = { fg = p.green },
		Question = { fg = p.accent },
	}

	for name, spec in pairs(groups) do
		vim.api.nvim_set_hl(0, name, spec)
	end

	vim.g.colors_name = mode == "light" and "ergo-light" or "ergo-dark"
	define_commands()
	vim.api.nvim_exec_autocmds("ColorScheme", { pattern = vim.g.colors_name })
end

define_commands()

return M
