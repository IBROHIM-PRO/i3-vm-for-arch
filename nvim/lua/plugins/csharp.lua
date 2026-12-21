-- C# with Microsoft's Roslyn language server (the one VS Code's C# Dev Kit
-- uses) instead of OmniSharp, whose Mason package points at a release asset
-- that no longer exists. The dotnet extra still supplies csharpier
-- (formatting), netcoredbg (debugger) and the test adapter.
return {
  {
    "seblyng/roslyn.nvim",
    ft = { "cs", "razor" },
    opts = {
      -- Find the .sln/.slnx even when a project sits outside its folder.
      broad_search = true,
    },
  },
  {
    "mason-org/mason.nvim",
    opts = { ensure_installed = { "roslyn-language-server" } },
  },
  {
    "neovim/nvim-lspconfig",
    opts = {
      servers = {
        omnisharp = { enabled = false },
        -- nvim-lspconfig's own config for the same server: roslyn.nvim
        -- starts it already, so a second copy would only use memory.
        roslyn_ls = { enabled = false },
      },
    },
  },
}
