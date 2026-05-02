begin
  username = ENV.fetch("GITLAB_ADMIN_USERNAME")
  password = ENV.fetch("GITLAB_ADMIN_PASSWORD")
  email = ENV.fetch("GITLAB_ADMIN_EMAIL")
  name = ENV.fetch("GITLAB_ADMIN_NAME")

  user = User.find_by(username: username)
  changed = false

  if user.nil?
    organization = if defined?(Organizations::Organization)
                     Organizations::Organization.default_organization || Organizations::Organization.first
                   end
    creator = User.admins.first
    params = {
      username: username,
      email: email,
      name: name,
      password: password,
      password_confirmation: password,
      skip_confirmation: true
    }
    params[:organization_id] = organization.id if organization

    result = Users::CreateService.new(creator, params).execute
    if result.respond_to?(:success?)
      raise result.message unless result.success?

      user = result.payload[:user]
    else
      user = result
    end
    changed = true
  end

  if !user.valid_password?(password)
    user.password = password
    user.password_confirmation = password
    changed = true
  end

  if user.email != email
    user.email = email
    changed = true
  end

  if user.name != name
    user.name = name
    changed = true
  end

  unless user.admin?
    user.admin = true
    changed = true
  end

  if user.namespace.nil?
    organization = if defined?(Organizations::Organization)
                     Organizations::Organization.default_organization || Organizations::Organization.first
                   end

    if organization && user.method(:assign_personal_namespace).arity != 0
      user.assign_personal_namespace(organization)
    else
      user.assign_personal_namespace
    end
    changed = true
  end

  unless user.confirmed?
    if user.respond_to?(:skip_confirmation!)
      user.skip_confirmation!
    elsif user.respond_to?(:confirmed_at)
      user.confirmed_at = Time.current
    end
    changed = true
  end

  unless user.save
    raise user.errors.full_messages.join("; ")
  end

  puts(changed ? "changed" : "ok")
rescue => e
  redacted = e.message.to_s.gsub(ENV.fetch("GITLAB_ADMIN_PASSWORD", ""), "[redacted]")
  warn("ERROR: #{e.class}: #{redacted}")
  exit 1
end
