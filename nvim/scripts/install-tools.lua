-- Install every Mason tool this config needs (LSP servers, formatters,
-- linters, debuggers) and wait for them, so the first real start is ready.
-- Run: nvim --headless -c "luafile install-tools.lua"
-- (Normally Mason does this in the background on first start; in --headless
-- mode Neovim would exit first and abort the installs.)
require("lazy").load({ plugins = { "mason.nvim", "mason-lspconfig.nvim", "nvim-lspconfig" } })

local tools = vim.deepcopy(LazyVim.opts("mason.nvim").ensure_installed or {})
local servers = LazyVim.opts("nvim-lspconfig").servers or {}
local to_package = require("mason-lspconfig").get_mappings().lspconfig_to_package
for name, cfg in pairs(servers) do
  if type(cfg) == "table" and cfg.enabled ~= false and cfg.mason ~= false and to_package[name] then
    table.insert(tools, to_package[name])
  end
end
table.sort(tools)
tools = vim.fn.uniq(tools)

local registry = require("mason-registry")
local refreshed = false
registry.refresh(function() refreshed = true end)
vim.wait(60000, function() return refreshed end, 200)

-- LazyVim may already have started some installs; start the rest.
local wanted = {}
for _, name in ipairs(tools) do
  local ok, pkg = pcall(registry.get_package, name)
  if ok then
    table.insert(wanted, pkg)
    if not pkg:is_installed() and not pkg:is_installing() then
      io.stdout:write("  ... " .. name .. "\n")
      pkg:install()
    end
  end
end

-- Wait until nothing is installing (up to 15 minutes), then report.
vim.wait(900000, function()
  for _, pkg in ipairs(wanted) do
    if pkg:is_installing() then return false end
  end
  return true
end, 500)

local failed = {}
for _, name in ipairs(tools) do
  local ok, pkg = pcall(registry.get_package, name)
  if not ok or not pkg:is_installed() then table.insert(failed, name) end
end
if #failed > 0 then
  io.stdout:write("  failed: " .. table.concat(failed, ", ") .. "\n")
  vim.cmd("cquit 1")
end
vim.cmd("qall")
