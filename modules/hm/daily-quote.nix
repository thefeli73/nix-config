{
  lib,
  pkgs,
  ...
}: let
  dailyQuote = pkgs.runCommand "daily-quote" {nativeBuildInputs = [pkgs.makeWrapper];} ''
    install -Dm644 ${./daily-quote/quotes.py} "$out/libexec/daily-quote/quotes.py"
    install -Dm644 ${./daily-quote/entries.py} "$out/libexec/daily-quote/entries.py"
    makeWrapper ${pkgs.python3}/bin/python3 "$out/bin/daily-quote" \
      --add-flags "-B $out/libexec/daily-quote/quotes.py"
  '';
  quoteCommand = "${dailyQuote}/bin/daily-quote";
in {
  _module.args.dailyQuote = dailyQuote;

  home.packages = [dailyQuote];

  home.activation.seedDailyQuote = lib.hm.dag.entryAfter ["writeBoundary"] ''
    run ${quoteCommand} seed || echo "Daily quote import failed. Continuing activation." >&2
  '';

  systemd.user.services.daily-quote-refresh = {
    Unit.Description = "Refresh the daily quote cache";
    Service = {
      Type = "oneshot";
      ExecStart = "${quoteCommand} scheduled";
    };
  };

  systemd.user.timers.daily-quote-refresh = {
    Unit.Description = "Fetch Thursday's issue at 19:00 and retry daily if missing";
    Timer = {
      OnCalendar = "*-*-* 19:00:00";
      Persistent = true;
    };
    Install.WantedBy = ["timers.target"];
  };
}
