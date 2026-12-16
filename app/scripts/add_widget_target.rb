# One-time setup, already applied to App.xcodeproj: adds the "play scorillion" home screen widget
# (ios/App/ScorillionWidget) as a WidgetKit extension, embeds it in the app, and gives both the
# group.io.scorillion.app App Group. Kept for reference; re-running it is a no-op.
#   gem install xcodeproj && ruby app/scripts/add_widget_target.rb
require "xcodeproj"
path = File.expand_path("../ios/App/App.xcodeproj", __dir__)
proj = Xcodeproj::Project.open(path)
exit 0 if proj.targets.any? { |t| t.name == "ScorillionWidget" }
app = proj.targets.find { |t| t.name == "App" }

# the plugin that feeds the widget lives in the app
app_group = proj.main_group["App"]
app.add_file_references([app_group.new_reference("WidgetPlugin.swift")])

w = proj.new_target(:app_extension, "ScorillionWidget", :ios, "16.0", nil, :swift)
grp = proj.main_group.new_group("ScorillionWidget", "ScorillionWidget")
w.add_file_references([grp.new_reference("ScorillionWidget.swift")])
w.add_resources([grp.new_reference("PressStart2P.ttf"), grp.new_reference("VT323.ttf")])
grp.new_reference("Info.plist")
grp.new_reference("ScorillionWidget.entitlements")
%w[WidgetKit SwiftUI].each { |f| w.add_system_framework(f) }
w.build_configurations.each do |c|
  s = c.build_settings
  s["PRODUCT_BUNDLE_IDENTIFIER"] = "io.scorillion.app.widget"
  s["PRODUCT_NAME"] = "$(TARGET_NAME)"
  s["INFOPLIST_FILE"] = "ScorillionWidget/Info.plist"
  s["CODE_SIGN_ENTITLEMENTS"] = "ScorillionWidget/ScorillionWidget.entitlements"
  s["SWIFT_VERSION"] = "5.0"
  s["TARGETED_DEVICE_FAMILY"] = "1,2"
  s["MARKETING_VERSION"] = "1.0"
  s["CURRENT_PROJECT_VERSION"] = "1"
  s["GENERATE_INFOPLIST_FILE"] = "YES"
  s["SKIP_INSTALL"] = "YES"
  s["LD_RUNPATH_SEARCH_PATHS"] = ["$(inherited)", "@executable_path/Frameworks", "@executable_path/../../Frameworks"]
end
app.build_configurations.each { |c| c.build_settings["CODE_SIGN_ENTITLEMENTS"] = "App/App.entitlements" }
app_group.new_reference("App.entitlements")

app.add_dependency(w)
embed = app.new_copy_files_build_phase("Embed Foundation Extensions")
embed.symbol_dst_subfolder_spec = :plug_ins
bf = embed.add_file_reference(w.product_reference, true)
bf.settings = { "ATTRIBUTES" => ["RemoveHeadersOnCopy"] }
proj.save
puts "added ScorillionWidget"
