-- Startup
hl.on("hyprland.start", function()
	hl.exec_cmd("hyprctl setcursor capitaine-cursors 32")
	hl.exec_cmd("wl-paste --type text --watch cliphist store")
	hl.exec_cmd("wl-paste --type image --watch cliphist store")
end)

-- Tiling and appearance
hl.config({
	general = {
		layout = "dwindle",
		gaps_in = 6,
		gaps_out = { top = 10, right = 15, bottom = 15, left = 15 },
		border_size = 1,
		allow_tearing = true,
	},
	dwindle = {
		preserve_split = true,
		smart_split = true,
	},
	render = {
		-- Attempt direct scanout for game content.
		direct_scanout = 2,
	},
	decoration = {
		rounding = 10,
		rounding_power = 3.5,
		shadow = { enabled = false },
		blur = {
			enabled = true,
			ignore_opacity = false,
			size = 3,
			passes = 1,
			popups = true,
		},
	},
	misc = {
		disable_hyprland_logo = true,
		disable_splash_rendering = true,
	},
})

hl.curve("fluid", { type = "bezier", points = { { 0.15, 0.85 }, { 0.25, 1 } } })
hl.curve("snappy", { type = "bezier", points = { { 0.3, 1 }, { 0.4, 1 } } })

hl.animation({ leaf = "windows", enabled = true, speed = 3, bezier = "fluid", style = "popin 5%" })
hl.animation({ leaf = "windowsOut", enabled = true, speed = 2.5, bezier = "snappy" })
hl.animation({ leaf = "fade", enabled = true, speed = 4, bezier = "snappy" })
hl.animation({ leaf = "workspaces", enabled = true, speed = 2, bezier = "snappy", style = "slidevert" })
hl.animation({ leaf = "layers", enabled = true, speed = 2, bezier = "snappy", style = "popin 70%" })
hl.animation({ leaf = "border", enabled = true, speed = 4, bezier = "fluid" })
hl.animation({ leaf = "borderangle", enabled = true, speed = 8, bezier = "fluid" })

hl.window_rule({
	match = { class = "^(cursor|obsidian)$", fullscreen = false },
	opacity = "0.9",
})

-- Allow tearing for Steam games.
hl.window_rule({
	match = { class = "^steam_app(_[0-9]+)?$" },
	immediate = true,
})

hl.layer_rule({
	match = { namespace = "^(waybar|rofi)$" },
	blur = true,
	ignore_alpha = 0.5,
})

-- Keep the selection border out of screenshots.
hl.layer_rule({
	match = { namespace = "^(hyprpicker|selection)$" },
	no_anim = true,
})

-- Keyboard and touchpad
hl.config({
	input = {
		kb_layout = "se",
		kb_variant = "nodeadkeys",
		accel_profile = "flat",
		repeat_delay = 300,
		repeat_rate = 30,
		touchpad = {
			natural_scroll = true,
			clickfinger_behavior = true,
		},
	},
	gestures = {
		workspace_swipe_forever = true,
		workspace_swipe_direction_lock = false,
		workspace_swipe_distance = 200,
		workspace_swipe_min_speed_to_force = 0,
	},
})

hl.gesture({ fingers = 3, direction = "vertical", action = "workspace" })

-- Keybindings
local bind = hl.bind
local dsp = hl.dsp
local exec = dsp.exec_cmd
local mod = "SUPER + "
local modAlt = mod .. "ALT + "

bind(mod .. "Return", exec("ghostty"))
bind(mod .. "E", exec("nautilus"))
bind(mod .. "space", exec("rofi-launcher"))
bind(mod .. "V", exec("cliphist list | rofi -dmenu | cliphist decode | wl-copy"))
bind("Print", exec("hyprshot-sdr -m region"))
bind(mod .. "Print", exec("hyprshot-sdr -m window"))
bind(modAlt .. "L", exec("random-hyprlock"))

bind(mod .. "C", dsp.window.close())
bind(mod .. "F", dsp.window.float({ action = "toggle" }))
bind(mod .. "mouse:272", dsp.window.drag(), { mouse = true })
bind(mod .. "mouse:273", dsp.window.resize(), { mouse = true })

-- Move focus with arrow keys or Vim keys.
for direction, key in pairs({ left = "H", down = "J", up = "K", right = "L" }) do
	bind(mod .. direction, dsp.focus({ direction = direction }))
	bind(mod .. key, dsp.focus({ direction = direction }))
end

bind(modAlt .. "J", dsp.focus({ workspace = "r+1" }))
bind(modAlt .. "K", dsp.focus({ workspace = "r-1" }))

-- Keep number-row bindings tied to their physical keys.
for workspace = 1, 9 do
	local key = "code:" .. (workspace + 9)
	bind(mod .. key, dsp.focus({ workspace = workspace }))
	bind(modAlt .. key, dsp.window.move({ workspace = workspace }))
end

local repeatWhileLocked = { locked = true, repeating = true }
bind("XF86AudioRaiseVolume", exec("wpctl set-volume @DEFAULT_AUDIO_SINK@ 1%+ --limit 1"), repeatWhileLocked)
bind("XF86AudioLowerVolume", exec("wpctl set-volume @DEFAULT_AUDIO_SINK@ 1%-"), repeatWhileLocked)
bind("XF86MonBrightnessUp", exec("brightnessctl set +10%"), repeatWhileLocked)
bind("XF86MonBrightnessDown", exec("brightnessctl set 10%-"), repeatWhileLocked)
bind("XF86AudioMute", exec("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"), { locked = true })
