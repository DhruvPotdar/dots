local M = {}

M.config = {
  default_user = 'ati',
  remote_base_path = '/app',
  last_robot_ip = nil,
  last_container = nil,
}

-- ---------------------------
-- Utilities
-- ---------------------------

local function check_dependencies()
  local required = { 'ssh', 'scp', 'git' }
  for _, cmd in ipairs(required) do
    if vim.fn.executable(cmd) == 0 then
      vim.notify(string.format('Required command "%s" not found in PATH', cmd), vim.log.levels.ERROR)
      return false
    end
  end
  return true
end

local function current_file()
  local f = vim.fn.expand '%:p'
  if f == '' then
    vim.notify('No file associated with current buffer', vim.log.levels.ERROR)
    return nil
  end
  return vim.fn.fnamemodify(f, ':p') -- normalized absolute path
end



local function relative_path()
  local file = current_file()
  if not file then
    return nil
  end

  local dir = vim.fn.fnamemodify(file, ':h')
  
  local top_root = vim.trim(vim.fn.systemlist({ 'git', '-C', dir, 'rev-parse', '--show-toplevel' })[1] or '')
  if top_root == '' then
    vim.notify('Not inside a git repository', vim.log.levels.ERROR)
    return nil
  end

  while true do
    local super = vim.trim(vim.fn.systemlist({ 'git', '-C', top_root, 'rev-parse', '--show-superproject-working-tree' })[1] or '')
    if super == '' then
      break
    end
    top_root = super
  end

  if vim.startswith(file, top_root) then
    return file:sub(#top_root + 2)
  end

  vim.notify('Could not determine relative path', vim.log.levels.ERROR)
  return nil
end
local function ssh_target(ip)
  return string.format('%s@%s', M.config.default_user, ip)
end

local function run_command(cmd)
  local output = vim.fn.systemlist(cmd)
  local success = vim.v.shell_error == 0
  return success, output
end

-- ---------------------------
-- Remote path handling
-- ---------------------------

local function ensure_remote_path(opts, callback)
  vim.notify('Checking if remote path exists...', vim.log.levels.INFO)

  vim.defer_fn(function()
    local check_cmd = {
      'ssh',
      opts.ssh,
      'docker',
      'exec',
      vim.fn.shellescape(opts.container),
      'test',
      '-e',
      vim.fn.shellescape(opts.remote_path),
    }

    local success = run_command(check_cmd)

    if success then
      vim.defer_fn(function()
        vim.notify('Remote path exists: ' .. opts.remote_path, vim.log.levels.INFO)
        callback(true)
      end, 250)
      return
    end

    vim.defer_fn(function()
      vim.notify('Remote path does not exist: ' .. opts.remote_path, vim.log.levels.WARN)

      vim.defer_fn(function()
        local choice = vim.fn.input 'Remote file does not exist. Create it? (y/n): '
        if choice ~= 'y' and choice ~= 'Y' then
          vim.notify('Cancelled: remote file does not exist', vim.log.levels.WARN)
          callback(false)
          return
        end

        local parent_dir = vim.fn.fnamemodify(opts.remote_path, ':h')

        local inner_cmd = string.format('mkdir -p %s && touch %s', vim.fn.shellescape(parent_dir), vim.fn.shellescape(opts.remote_path))
        local mkdir_cmd = {
          'ssh',
          opts.ssh,
          'docker',
          'exec',
          vim.fn.shellescape(opts.container),
          'sh',
          '-c',
          vim.fn.shellescape(inner_cmd),
        }

        local create_success, output = run_command(mkdir_cmd)

        vim.defer_fn(function()
          if not create_success then
            vim.notify('Failed to create remote path: ' .. opts.remote_path .. '\n' .. table.concat(output, '\n'), vim.log.levels.ERROR)
            callback(false)
            return
          end

          vim.notify('Created remote path: ' .. opts.remote_path, vim.log.levels.INFO)
          vim.defer_fn(function()
            callback(true)
          end, 250)
        end, 250)
      end, 250)
    end, 250)
  end, 250)
end

-- ---------------------------
-- Copy logic
-- ---------------------------

local function copy_file(opts, on_complete)
  local remote_tmp = '/tmp/nvim_copy_' .. vim.fn.fnamemodify(opts.local_path, ':t') .. '_' .. os.time()

  local remote_final = M.config.remote_base_path .. '/' .. opts.relative_path

  -- Debug (enable if diagnosing)
  -- vim.notify("Remote final path: " .. remote_final)

  ensure_remote_path({
    ssh = opts.ssh,
    container = opts.container,
    remote_path = remote_final,
  }, function(path_ok)
    if not path_ok then
      if on_complete then on_complete(false) end
      return
    end

    -- Step 1: SCP to remote host
    vim.defer_fn(function()
      vim.notify('Copying file to remote host...', vim.log.levels.INFO)

      vim.defer_fn(function()
        local scp_cmd = {
          'scp',
          opts.local_path,
          opts.ssh .. ':' .. remote_tmp,
        }

        local scp_success, scp_output = run_command(scp_cmd)

        vim.defer_fn(function()
          if not scp_success then
            vim.notify('Failed to copy file to remote host\n' .. table.concat(scp_output, '\n'), vim.log.levels.ERROR)
            if on_complete then on_complete(false) end
            return
          end

          -- Step 2: docker cp into container
          vim.defer_fn(function()
            vim.notify('Copying file into container...', vim.log.levels.INFO)

            vim.defer_fn(function()
              local docker_cp_cmd = {
                'ssh',
                opts.ssh,
                'docker',
                'cp',
                vim.fn.shellescape(remote_tmp),
                vim.fn.shellescape(opts.container .. ':' .. remote_final),
              }

              local docker_success, docker_output = run_command(docker_cp_cmd)

              vim.defer_fn(function()
                if not docker_success then
                  vim.notify('Failed to copy file to container\n' .. table.concat(docker_output, '\n'), vim.log.levels.ERROR)
                  if on_complete then on_complete(false) end
                  return
                end

                -- Step 3: cleanup
                run_command {
                  'ssh',
                  opts.ssh,
                  'rm',
                  '-f',
                  vim.fn.shellescape(remote_tmp),
                }

                vim.defer_fn(function()
                  vim.notify(string.format('✓ Successfully copied to %s:%s', opts.container, remote_final), vim.log.levels.INFO)
                  if on_complete then on_complete(true) end
                end, 250)
              end, 250)
            end, 250)
          end, 250)
        end, 250)
      end, 250)
    end, 250)
  end)
end

-- ---------------------------
-- Public API
-- ---------------------------

function M.copy_to_robot()
  if not check_dependencies() then
    return
  end

  local rel = relative_path()
  if not rel then
    return
  end

  local local_path = current_file()
  if not local_path then
    return
  end

  vim.ui.input({
    prompt = 'Robot IP address: ',
    default = M.config.last_robot_ip or '',
  }, function(ip)
    if not ip or ip == '' then
      return
    end
    M.config.last_robot_ip = ip

    vim.ui.input({
      prompt = 'Container name: ',
      default = M.config.last_container or '',
    }, function(container)
      if not container or container == '' then
        return
      end
      M.config.last_container = container

      copy_file {
        ssh = ssh_target(ip),
        container = container,
        local_path = local_path,
        relative_path = rel,
      }
    end)
  end)
end

function M.copy_to_robot_quick()
  if not check_dependencies() then
    return
  end

  if not M.config.last_robot_ip or not M.config.last_container then
    vim.notify('No previous robot/container found, using full copy', vim.log.levels.WARN)
    M.copy_to_robot()
    return
  end

  local rel = relative_path()
  if not rel then
    return
  end

  local local_path = current_file()
  if not local_path then
    return
  end

  copy_file {
    ssh = ssh_target(M.config.last_robot_ip),
    container = M.config.last_container,
    local_path = local_path,
    relative_path = rel,
  }
end

function M.copy_changed_to_robot()
  if not check_dependencies() then
    return
  end

  local file = current_file()
  if not file then return end

  local dir = vim.fn.fnamemodify(file, ':h')
  local top_root = vim.trim(vim.fn.systemlist({ 'git', '-C', dir, 'rev-parse', '--show-toplevel' })[1] or '')
  if top_root == '' then
    vim.notify('Not inside a git repository', vim.log.levels.ERROR)
    return
  end

  while true do
    local super = vim.trim(vim.fn.systemlist({ 'git', '-C', top_root, 'rev-parse', '--show-superproject-working-tree' })[1] or '')
    if super == '' then
      break
    end
    top_root = super
  end

  local diff_files = vim.fn.systemlist({ 'git', '-C', top_root, 'diff', '--name-only', 'HEAD' })
  local untracked_files = vim.fn.systemlist({ 'git', '-C', top_root, 'ls-files', '--others', '--exclude-standard' })
  
  local changed_files = {}
  local seen = {}

  local function add_files(list)
    for _, f in ipairs(list) do
      if f ~= '' and not seen[f] then
        -- make sure it's a file, not a directory (like a submodule)
        local abs_path = top_root .. '/' .. f
        if vim.fn.isdirectory(abs_path) == 0 and vim.fn.filereadable(abs_path) == 1 then
          table.insert(changed_files, {
            local_path = abs_path,
            relative_path = f
          })
          seen[f] = true
        end
      end
    end
  end

  add_files(diff_files)
  add_files(untracked_files)

  if #changed_files == 0 then
    vim.notify('No changed files found in git worktree.', vim.log.levels.INFO)
    return
  end

  local function do_copy(ip, container)
    local function process_next(index)
      if index > #changed_files then
        vim.notify('Finished copying all changed files.', vim.log.levels.INFO)
        return
      end
      
      local file_info = changed_files[index]
      vim.notify(string.format('Processing %d/%d: %s', index, #changed_files, file_info.relative_path), vim.log.levels.INFO)

      copy_file({
        ssh = ssh_target(ip),
        container = container,
        local_path = file_info.local_path,
        relative_path = file_info.relative_path,
      }, function()
        -- Move to next file regardless of success/failure
        process_next(index + 1)
      end)
    end
    
    process_next(1)
  end

  if M.config.last_robot_ip and M.config.last_container then
    do_copy(M.config.last_robot_ip, M.config.last_container)
  else
    vim.ui.input({
      prompt = 'Robot IP address: ',
      default = M.config.last_robot_ip or '',
    }, function(ip)
      if not ip or ip == '' then return end
      M.config.last_robot_ip = ip

      vim.ui.input({
        prompt = 'Container name: ',
        default = M.config.last_container or '',
      }, function(container)
        if not container or container == '' then return end
        M.config.last_container = container
        do_copy(ip, container)
      end)
    end)
  end
end

function M.setup(opts)
  M.config = vim.tbl_extend('force', M.config, opts or {})

  vim.api.nvim_create_user_command('CopyToRobot', M.copy_to_robot, {})
  vim.api.nvim_create_user_command('CopyToRobotQuick', M.copy_to_robot_quick, {})
  vim.api.nvim_create_user_command('CopyChangedToRobot', M.copy_changed_to_robot, {})

  vim.keymap.set('n', '<leader>mC', '<cmd>CopyToRobot<CR>', { desc = 'Copy to robot (prompt)' })
  vim.keymap.set('n', '<leader>mc', '<cmd>CopyToRobotQuick<CR>', { desc = 'Copy to robot (quick)' })
  vim.keymap.set('n', '<leader>mA', '<cmd>CopyChangedToRobot<CR>', { desc = 'Copy all changed files to robot' })
end

return M
