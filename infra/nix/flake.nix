{
  description = "New ACE isolated development and build toolchain";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/2786a2a72088ecf32aea5b3ec52099e6a7cff78f";
  inputs.riftri-src = { url = "github:assistant-ui/riftri/e9530ec24dbc513d6c617af4935a6f8195d98213"; flake = false; };
  outputs = { nixpkgs, riftri-src, ... }: let
    system = "x86_64-linux";
    pkgs = import nixpkgs { inherit system; };
    nodeVersion = builtins.replaceStrings ["\n" "\r"] ["" ""] (builtins.readFile ./node-version);
    pnpm = import ./pnpm.nix { inherit pkgs; };
    riftri = import ./riftri-source.nix { inherit pkgs riftri-src; };
  in assert pkgs.nodejs_24.version == nodeVersion; {
    packages.${system} = { ace-pnpm = pnpm; ace-riftri = riftri; ace-riftri-upstream = import ./riftri.nix { inherit pkgs; }; };
    devShells.${system}.default = pkgs.mkShell {
      packages = with pkgs; [ python314 uv nodejs_24 git curl jq kubernetes-helm kubectl buildkit runc skopeo osv-scanner yq-go ] ++ [ pnpm riftri ];
      LD_LIBRARY_PATH = "${pkgs.stdenv.cc.cc.lib}/lib";
      OPENSPEC_TELEMETRY = "0";
      OPENSPEC_NO_UPDATE_CHECK = "1";
      CODEGRAPH_TELEMETRY = "0";
    };
  };
}
