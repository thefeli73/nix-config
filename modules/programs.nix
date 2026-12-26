{
  pkgs,
  pkgs-unstable,
  ...
}: let
  lock-false = {
    Value = false;
    Status = "locked";
  };
  lock-true = {
    Value = true;
    Status = "locked";
  };
  firefoxExtensionSettings = {
    "*".installation_mode = "normal_installed";
    # uBlock Origin:
    "uBlock0@raymondhill.net" = {
      install_url = "https://addons.mozilla.org/firefox/downloads/latest/ublock-origin/latest.xpi";
      installation_mode = "force_installed";
    };
    # Privacy Badger:
    "jid1-MnnxcxisBPnSXQ@jetpack" = {
      install_url = "https://addons.mozilla.org/firefox/downloads/latest/privacy-badger17/latest.xpi";
      installation_mode = "force_installed";
    };
  };
  firefox-drm = pkgs.symlinkJoin {
    name = "firefox-drm";
    paths = [
      (pkgs.writeShellScriptBin "firefox-drm" ''
        mkdir -p "$HOME/.mozilla/firefox/firefox-drm"
        exec ${pkgs.lib.getBin pkgs.firefox}/bin/firefox \
          --no-remote \
          --profile "$HOME/.mozilla/firefox/firefox-drm" \
          "$@"
      '')
      (pkgs.makeDesktopItem {
        name = "firefox-drm";
        desktopName = "Firefox (DRM)";
        exec = "firefox-drm %U";
        icon = "firefox";
        categories = ["Network" "WebBrowser"];
      })
    ];
  };
in {
  nixpkgs.overlays = [
    (final: prev: {
      nextcloud-client = prev.nextcloud-client.overrideAttrs (old: {
        # Backport the Qt 6.12 build fix until Nixpkgs includes it.
        patches =
          (old.patches or [])
          ++ prev.lib.optional (old.version == "35.0.3") (final.fetchurl {
            url = "https://github.com/nextcloud/desktop/commit/92686eb1eb2a2ae93170808338141e3d5823b13e.patch";
            hash = "sha256-NhEodeDLV+zLn5PJmteruSJjeCFQ8DsgTKGkADxrU+k=";
          });
      });
    })
  ];

  # Keep servers and credentials in the user's writable Konversation profile.
  environment.etc."xdg/konversationrc".text = import ./konversation.nix pkgs.lib;

  # Common packages for ALL systems
  environment.systemPackages = with pkgs; [
    # misc
    xdg-user-dirs

    # networking
    wget
    whois
    dig
    intermodal

    # files
    unzip
    ncdu

    # security
    gnupg
    openssl
    kdePackages.kleopatra

    # cli tools
    jq
    ripgrep
    yq-go
    pciutils
    lm_sensors
    mesa-demos
    btop
    lazygit
    pkgs-unstable.gitea-cli
    glab
    alejandra
    fastfetch
    astroterm # Star map/planetarium

    # Development
    gitkraken
    git-filter-repo
    git-secrets

    bun
    python3
    ansible
    hugo
    nodejs_24
    pnpm_12
    playwright
    playwright-driver.browsers
    pkgs-unstable.agent-browser # Headless browser automation CLI for AI agents
    pkgs-unstable.opencode-desktop
    docker-buildx
    pgadmin4-desktopmode
    postgresql_15
    beam27Packages.erlang
    beam27Packages.erlfmt
    beam27Packages.rebar3
    gnumake
    gcc
    libgcc
    nil
    sqlite

    # Common programs
    firefox-drm
    ghostty
    nextcloud-client
    pkgs-unstable.signal-desktop
    slack
    kdePackages.konversation
    libreoffice
    tor-browser
    ungoogled-chromium
    plexamp
    remmina

    # Audio / Visual
    pkgs-unstable.audacity
    pkgs-unstable.lame
    loupe # Image viewer
    zathura # PDF viewer
    pastel # generate, analyze, convert and manipulate colors
    inkscape # Vector editor
    krita # Image editor
    kdePackages.kolourpaint # Simple Image editor
    darktable # Raw editor
    imagemagick # Image processing
    mpv # Video player
    yt-dlp # Media downloader
    cava # Audio visualizer
    wireplumber # Audio server
    pavucontrol # Audio control

    # Health
    stretchly # Break reminder
  ];

  programs = {
    # Runtime linker for editor-downloaded language servers on NixOS
    nix-ld.enable = true;

    # Zoxide for quick directory navigation
    zoxide = {
      enable = true;
      flags = ["--cmd cd"];
    };

    # Friendly shell
    fish = {
      enable = true;
      interactiveShellInit = ''
        set fish_greeting # Disable greeting
      '';
      shellAliases = {
        "eza" = "eza --icons=always --color-scale --hyperlink";
      };
      shellAbbrs = {
        # Common abbreviations
        ".." = "cd ..";
        "..." = "cd ../..";
        "...." = "cd ../../../";
        "....." = "cd ../../../../";
        "cp" = "cp -v";
        "la" = "eza -la";
        "l" = "eza -l";
        "cat" = "bat -pp";
        "ps" = "ps au | bat -ppl conf";
        "lsmod" = "lsmod | bat -ppl conf";
        "sensors" = "sensors | bat -ppl cpuinfo";
        "lscpu" = "lscpu | bat -ppl cpuinfo";
        "c" = "clear";
        "lsblk" = "lsblk | bat -ppl conf";
        "free" = "free -h | bat -ppl cpuinfo";
        "tree" = "eza -lT";
        "mkdir" = "mkdir -p";
        "mv" = "mv -v";
        "rm" = "rm -v";

        # Specific program abbreviations
        "astroterm" = "astroterm --fps 60 --speed 60 --metadata --unicode --color --city Göteborg --label-thresh 1 --threshold 4";
        "lg" = "lazygit";
        "oc" = "opencode";

        # Work abbreviations
        "jumpc" = "ssh prod-admin-jump1.infra.csbnet.se";
        "jumpn" = "ssh prod-jump-got1.infra.brainmill.com";
        "proxc" = "ssh -L1337:172.18.200.21:8006 prod-admin-jump1.infra.csbnet.se";
        "proxn" = "ssh -L1338:[2a09:2681:ffff:13::104]:8006 prod-jump-got1.infra.brainmill.com";
        "ups1c" = "ssh -L1339:172.18.79.1:80 prod-admin-jump1.infra.csbnet.se";
        "ups2c" = "ssh -L1340:172.18.79.3:80 prod-admin-jump1.infra.csbnet.se";
      };
    };

    # Starship shell prompt
    starship = {
      enable = true;
      transientPrompt.enable = true;
      presets = ["nerd-font-symbols"];
      settings = {
        add_newline = false;
        format = "[](color_orange)$os$username[](bg:color_yellow fg:color_orange)$directory[](fg:color_yellow bg:color_aqua)$git_branch$git_status[](fg:color_aqua bg:color_blue)$c$cpp$rust$golang$nodejs$php$java$kotlin$haskell$python[ ](fg:color_blue)$line_break$character";
        palette = "gruvbox_dark";
        palettes = {
          gruvbox_dark = {
            color_fg0 = "#fbf1c7";
            color_bg1 = "#3c3836";
            color_bg3 = "#665c54";
            color_blue = "#458588";
            color_aqua = "#689d6a";
            color_green = "#98971a";
            color_orange = "#d65d0e";
            color_purple = "#b16286";
            color_red = "#cc241d";
            color_yellow = "#d79921";
          };
        };
        os = {
          disabled = false;
          style = "bg:color_orange fg:color_fg0";
          symbols = {
            Windows = "󰍲";
            Mint = "󰣭";
            Macos = "󰀵";
            Manjaro = "";
            Debian = "󰣚";
            NixOS = "";
          };
        };
        username = {
          show_always = true;
          style_user = "bg:color_orange fg:color_fg0";
          style_root = "bg:color_orange fg:color_fg0";
          format = "[ $user ]($style)";
        };
        directory = {
          style = "fg:color_fg0 bg:color_yellow";
          format = "[ $path ]($style)";
          truncation_length = 3;
          fish_style_pwd_dir_length = 1;
        };
        git_branch = {
          symbol = "";
          style = "bg:color_aqua";
          format = "[[ $symbol $branch ](fg:color_fg0 bg:color_aqua)]($style)";
        };
        git_status = {
          style = "bg:color_aqua";
          format = "[[($all_status$ahead_behind )](fg:color_fg0 bg:color_aqua)]($style)";
        };
        nodejs = {
          symbol = "󰎙";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        c = {
          symbol = " ";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        cpp = {
          symbol = " ";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        rust = {
          symbol = "";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        golang = {
          symbol = "";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        php = {
          symbol = "";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        java = {
          symbol = "";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        kotlin = {
          symbol = "";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        haskell = {
          symbol = "";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        python = {
          symbol = "";
          style = "bg:color_blue";
          format = "[[ $symbol( $version) ](fg:color_fg0 bg:color_blue)]($style)";
        };
        line_break = {
          disabled = false;
        };
        character = {
          disabled = false;
          success_symbol = "[](bold fg:color_green)";
          error_symbol = "[](bold fg:color_red)";
          vimcmd_symbol = "[](bold fg:color_green)";
          vimcmd_replace_one_symbol = "[](bold fg:color_purple)";
          vimcmd_replace_symbol = "[](bold fg:color_purple)";
          vimcmd_visual_symbol = "[](bold fg:color_yellow)";
        };
      };
    };
    # Direnv for automatic environment loading
    direnv = {
      enable = true;
      enableFishIntegration = true;
    };

    # Cat replacement
    bat = {
      enable = true;
      settings = {
        theme = "gruvbox-dark";
      };
    };

    # Vim editor
    vim.enable = true;
    ssh.extraConfig = "";
    gnupg.agent = {
      enable = true;
      enableSSHSupport = true;
    };
    git = {
      enable = true;
      lfs.enable = true;
      config = {
        user.name = "Felix Schulze";
        user.email = "admin@schulze.network";
        init.defaultBranch = "main";
        pull.rebase = true;
        push.autoSetupRemote = true;
      };
    };
    java.enable = true;

    # programs
    firefox = {
      enable = true;
      nativeMessagingHosts.packages = [pkgs.ff2mpv];
      policies = {
        /*
        ---- POLICIES ----
        */
        DisableTelemetry = true;
        DisableFirefoxStudies = true;
        EnableTrackingProtection = {
          Value = true;
          Locked = true;
          Cryptomining = true;
          Fingerprinting = true;
        };
        DisablePocket = true;
        FirefoxHome = {
          Snippets = false;
          TopSites = false;
          SponsoredTopSites = false;
          SponsoredPocket = false;
        };
        HttpsOnlyMode = "force_enabled";
        DNSOverHTTPS = {
          Enabled = true;
          ProviderURL = "https://dns.schulze.network/dns-query";
          Locked = true;
          Fallback = true;
        };
        PasswordManagerEnabled = false;
        /*
        ---- PREFERENCES ----
        */
        Preferences = {
          "extensions.activeThemeID" = {
            Value = "{21ab01a8-2464-4824-bccb-6db15659347e}";
            Status = "locked";
          };
          "sidebar.animation.duration-ms" = {
            Value = 50;
            Status = "locked";
          };
          "sidebar.animation.expand-on-hover.duration-ms" = {
            Value = 50;
            Status = "locked";
          };
          "sidebar.verticalTabs" = lock-true;
          "sidebar.position_start" = lock-false;
        };
        /*
        ---- EXTENSIONS ----
        */
        # Check about:support for extension/add-on ID strings.
        # Valid strings for installation_mode are "allowed", "blocked", "force_installed" and "normal_installed".
        ExtensionSettings = firefoxExtensionSettings;
      };
    };
    thunderbird = {
      enable = true;
      policies = {
        DisableTelemetry = true;
        DisableFirefoxStudies = true;
        DisablePocket = true;
        DNSOverHTTPS = {
          Enable = true;
          Provider = "dns.schulze.network";
          Locked = false;
          Fallback = true;
        };
        ExtensionSettings = {
          "cloud@johannes-endres.de" = {
            installation_mode = "force_installed";
            install_url = "https://addons.thunderbird.net/thunderbird/downloads/latest/filelink-nextcloud-owncloud/addon-987761-latest.xpi";
          };
          "dkim_verifier@pl" = {
            installation_mode = "force_installed";
            install_url = "https://addons.thunderbird.net/thunderbird/downloads/latest/dkim-verifier/addon-438634-latest.xpi";
          };
          "gruvbox-dark@calch.themes.thunderbird.net" = {
            installation_mode = "force_installed";
            install_url = "https://addons.thunderbird.net/thunderbird/downloads/latest/gruvbox-dark-thunderbird/addon-987835-latest.xpi";
          };
        };
      };
    };
    steam = {
      enable = true;
      gamescopeSession.enable = true;
      remotePlay.openFirewall = true;
      dedicatedServer.openFirewall = true;
    };
    wireshark = {
      enable = true;
      package = pkgs.wireshark;
    };
    evince.enable = true; # PDF viewer
    mtr.enable = true; # traceroute + ping tool
  };

  # enable and configure Docker
  virtualisation.docker.enable = true;

  # enable VMs
  programs.virt-manager.enable = true;
  virtualisation = {
    libvirtd = {
      enable = true;
      qemu = {
        swtpm.enable = true;
      };
    };
    spiceUSBRedirection.enable = true;
  };
}
