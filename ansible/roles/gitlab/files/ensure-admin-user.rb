begin
  username = ENV.fetch("GITLAB_ADMIN_USERNAME")
  password = ENV.fetch("GITLAB_ADMIN_PASSWORD")
  email = ENV.fetch("GITLAB_ADMIN_EMAIL")
  name = ENV.fetch("GITLAB_ADMIN_NAME")
  organization = if defined?(Organizations::Organization)
                   Organizations::Organization.default_organization || Organizations::Organization.first
                 end

  user = User.find_by(username: username)
  changed = false

  if user.nil?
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

  if organization
    if user.respond_to?(:organization_id) && user.organization_id != organization.id
      user.organization_id = organization.id
      changed = true
    elsif user.respond_to?(:organization) && user.organization != organization
      user.organization = organization
      changed = true
    end

    if defined?(Organizations::OrganizationUser)
      default_org_access_level = if Organizations::OrganizationUser.respond_to?(:access_levels)
                                   Organizations::OrganizationUser.access_levels.fetch("default", 10)
                                 else
                                   10
                                 end
      organization_user = Organizations::OrganizationUser.find_by(user: user)

      if organization_user.nil?
        Organizations::OrganizationUser.create!(
          organization: organization,
          user: user,
          access_level: default_org_access_level
        )
        changed = true
      else
        if organization_user.organization_id != organization.id
          organization_user.organization = organization
          changed = true
        end
        if organization_user.access_level.nil?
          organization_user.access_level = default_org_access_level
          changed = true
        end
        organization_user.save! if organization_user.changed?
      end
    end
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
    if organization && user.method(:assign_personal_namespace).arity != 0
      user.assign_personal_namespace(organization)
    else
      user.assign_personal_namespace
    end
    changed = true
  end

  if organization && user.namespace
    namespace = user.namespace
    if namespace.respond_to?(:organization_id) && namespace.organization_id != organization.id
      namespace.organization_id = organization.id
      namespace.save! if namespace.changed?
      changed = true
    elsif namespace.respond_to?(:organization) && namespace.organization != organization
      namespace.organization = organization
      namespace.save! if namespace.changed?
      changed = true
    end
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
