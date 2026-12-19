// Native GTK4 shell for Aurora, Marine, FreeXP and FreeWin11 desktop personalities.
// This is a Linux/GTK user-space shell client, not a compositor or a Koronos
// syscall port. Koronos GUI readiness remains gated on real process execution,
// graphics/input services, and an OS-native compositor/session implementation.
#include <gtk/gtk.h>
#include "chm_namespace.hpp"
#include "chm_shell_services.hpp"
#include <cstring>
#include <memory>
#include <string>
#include <vector>
#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <cstdlib>

namespace {
const char* desktop_id = "aurora";
bool self_test = false;
int semantic_icon_failures = 0;
GtkLabel* status_label = nullptr;

const char* desktop_name() {
  if (std::strcmp(desktop_id, "marine") == 0) return "Marine Blue Desktop";
  if (std::strcmp(desktop_id, "freexp") == 0) return "FreeXP Classic Desktop";
  if (std::strcmp(desktop_id, "freewin11") == 0) return "FreeWin11 Desktop";
  return "Aurora Wayland Glass Desktop";
}

chm::shell::ChangeBroker change_broker(256);
std::string shell_session_id="gtk-session-"+std::to_string(static_cast<unsigned long long>(getpid()));
void home_changed(GFileMonitor*,GFile*file,GFile*,GFileMonitorEvent event,gpointer){
 const char*kind="changed";
 if(event==G_FILE_MONITOR_EVENT_CREATED)kind="created";
 else if(event==G_FILE_MONITOR_EVENT_DELETED)kind="deleted";
 else if(event==G_FILE_MONITOR_EVENT_MOVED||event==G_FILE_MONITOR_EVENT_RENAMED)kind="renamed";
 gchar*path=file?g_file_get_path(file):nullptr;std::string item="fs:/";
 if(path){const std::string root=g_get_home_dir();std::string full(path);if(full.rfind(root+"/",0)==0)item+=full.substr(root.size()+1);else if(full!=root)item+="external";g_free(path);}
 change_broker.publish(shell_session_id,kind,item);
}
void set_status(const std::string& text) {
  if (status_label) gtk_label_set_text(status_label, text.c_str());
}

bool spawn_command(const char* program, const char* argument) {
  gchar* path = g_find_program_in_path(program);
  if (!path) return false;
  g_free(path);
  gchar* argv[3] = {const_cast<gchar*>(program),
                    const_cast<gchar*>(argument), nullptr};
  if (!argument) argv[1] = nullptr;
  GError* error = nullptr;
  const gboolean started = g_spawn_async(
      nullptr, argv, nullptr,
      G_SPAWN_SEARCH_PATH,
      nullptr, nullptr, nullptr, &error);
  if (!started) {
    set_status(std::string(program) + ": " +
               (error ? error->message : "process launch failed"));
    if (error) g_error_free(error);
  }
  return started;
}


struct NamespaceBrowserState {
  std::unique_ptr<chm::namespace_fs::ReadOnlyFilesystemNamespace> provider;
  std::vector<std::string> history{"fs:/"};
  GtkWidget* list=nullptr; GtkWidget* location=nullptr; GtkWidget* status=nullptr;
};
struct NamespaceRowData { std::string id; std::string kind; };
void render_namespace(NamespaceBrowserState* state) {
  GtkWidget* child=gtk_widget_get_first_child(state->list);
  while(child){GtkWidget* next=gtk_widget_get_next_sibling(child);gtk_list_box_remove(GTK_LIST_BOX(state->list),child);child=next;}
  const std::string parent=state->history.back();gtk_label_set_text(GTK_LABEL(state->location),parent.c_str());
  try{
    const auto page=state->provider->enumerate(parent,0,256);
    for(const auto&item:page.entries){
      const std::string detail=item.name+"  ·  "+item.kind+(item.kind=="file"?"  ·  "+std::to_string(item.size)+" bytes":"");
      GtkWidget* row=gtk_list_box_row_new();GtkWidget* label=gtk_label_new(detail.c_str());gtk_label_set_xalign(GTK_LABEL(label),0.0f);
      gtk_widget_set_margin_start(label,10);gtk_widget_set_margin_end(label,10);gtk_widget_set_margin_top(label,8);gtk_widget_set_margin_bottom(label,8);
      gtk_list_box_row_set_child(GTK_LIST_BOX_ROW(row),label);
      auto* data=new NamespaceRowData{item.id,item.kind};g_object_set_data_full(G_OBJECT(row),"chm-namespace-row",data,[](gpointer v){delete static_cast<NamespaceRowData*>(v);});
      gtk_list_box_append(GTK_LIST_BOX(state->list),row);
    }
    gtk_label_set_text(GTK_LABEL(state->status),page.has_more?"Read-only view: first 256 entries shown.":"Read-only view: file contents and write operations are not exposed.");
  }catch(const std::exception&e){gtk_label_set_text(GTK_LABEL(state->status),e.what());}
}
void namespace_row_activated(GtkListBox*,GtkListBoxRow*row,gpointer data){
 auto*state=static_cast<NamespaceBrowserState*>(data);auto*item=static_cast<NamespaceRowData*>(g_object_get_data(G_OBJECT(row),"chm-namespace-row"));if(!item)return;
 if(item->kind=="directory"){state->history.push_back(item->id);render_namespace(state);}
 else if(item->kind=="symlink")gtk_label_set_text(GTK_LABEL(state->status),"Symlinks are shown but never followed.");
 else gtk_label_set_text(GTK_LABEL(state->status),"Read-only item selected. File contents are not opened by this provider.");
}
void namespace_back_clicked(GtkButton*,gpointer data){auto*state=static_cast<NamespaceBrowserState*>(data);if(state->history.size()>1)state->history.pop_back();render_namespace(state);}
struct SearchUiState { GtkLabel* result=nullptr; };
void search_changed(GtkSearchEntry* entry,gpointer data){
 auto*state=static_cast<SearchUiState*>(data);const char*raw=gtk_editable_get_text(GTK_EDITABLE(entry));
 if(!raw||!*raw){gtk_label_set_text(state->result,"Search files and folders in your home directory.");return;}
 try{chm::namespace_fs::ReadOnlyFilesystemNamespace fs(g_get_home_dir());chm::shell::FilesystemQueryProvider query(fs);auto hits=query.search(raw,40,12);std::string summary=std::to_string(hits.size())+" match(es): ";for(std::size_t i=0;i<hits.size()&&i<6;++i){if(i)summary+=", ";summary+=hits[i].entry.name;}if(hits.size()>6)summary+=" …";gtk_label_set_text(state->result,summary.c_str());}
 catch(const std::exception&e){gtk_label_set_text(state->result,e.what());}
}
chm::shell::TaskbarHoverActivator taskbar_hover(500);
gboolean hover_open_menu(gpointer data){auto*button=GTK_WIDGET(data);g_object_set_data(G_OBJECT(button),"chm-hover-timer",nullptr);if(taskbar_hover.should_activate(static_cast<std::uint64_t>(g_get_monotonic_time()/1000)))gtk_menu_button_popup(GTK_MENU_BUTTON(button));return G_SOURCE_REMOVE;}
void taskbar_hover_enter(GtkEventControllerMotion*,double,double,gpointer data){auto*button=GTK_WIDGET(data);if(g_object_get_data(G_OBJECT(button),"chm-hover-timer"))return;taskbar_hover.enter(static_cast<std::uint64_t>(g_get_monotonic_time()/1000));guint id=g_timeout_add(500,hover_open_menu,button);g_object_set_data(G_OBJECT(button),"chm-hover-timer",GUINT_TO_POINTER(id));}
void taskbar_hover_leave(GtkEventControllerMotion*,gpointer data){taskbar_hover.leave();auto*button=GTK_WIDGET(data);gpointer stored=g_object_get_data(G_OBJECT(button),"chm-hover-timer");if(stored){g_source_remove(GPOINTER_TO_UINT(stored));g_object_set_data(G_OBJECT(button),"chm-hover-timer",nullptr);}}
GdkContentProvider* prepare_app_drag(GtkDragSource*,double,double,gpointer data){const char*action=static_cast<const char*>(data);std::string payload="app:"+std::string(action?action:"");return gdk_content_provider_new_typed(G_TYPE_STRING,payload.c_str());}
bool create_desktop_shortcut(const std::string& action){
 std::string exec;const char*name=nullptr;
 if(action=="terminal"){exec="x-terminal-emulator";name="Terminal";}
 else if(action=="files"){gchar*uri=g_filename_to_uri(g_get_home_dir(),nullptr,nullptr);if(!uri)return false;exec=std::string("xdg-open ")+uri;g_free(uri);name="Files";}
 else if(action=="browser"){exec="xdg-open https://www.example.com";name="Web";}
 else if(action=="settings"){exec="gnome-control-center";name="Settings";}
 else if(action=="dos"){exec="dosbox";name="DOS Applications";}
 else return false;
 const char*desktop=g_get_user_special_dir(G_USER_DIRECTORY_DESKTOP);if(!desktop||!*desktop)return false;
 struct stat st{};if(lstat(desktop,&st)!=0||!S_ISDIR(st.st_mode))return false;
 char*real_desktop=realpath(desktop,nullptr);char*real_home=realpath(g_get_home_dir(),nullptr);
 if(!real_desktop||!real_home){free(real_desktop);free(real_home);return false;}
 std::string dir(real_desktop),home(real_home);free(real_desktop);free(real_home);
 if(dir.size()<=home.size()||dir.compare(0,home.size(),home)!=0||dir[home.size()]!='/')return false;
 const std::string file=dir+"/Chimera-"+action+".desktop";
 const int fd=open(file.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0700);
 if(fd<0)return false;
 const std::string body=std::string("[Desktop Entry]\nType=Application\nName=")+name+"\nExec="+exec+"\nTerminal=false\n";
 std::size_t done=0;while(done<body.size()){const ssize_t n=write(fd,body.data()+done,body.size()-done);if(n<=0){close(fd);unlink(file.c_str());return false;}done+=static_cast<std::size_t>(n);}
 const bool synced=fsync(fd)==0;const bool closed=close(fd)==0;const bool ok=synced&&closed;if(!ok)unlink(file.c_str());return ok;
}
gboolean accept_shortcut_drop(GtkDropTarget*,const GValue*value,double,double,gpointer data){
 if(!G_VALUE_HOLDS_STRING(value)) return FALSE;
 const char*payload=g_value_get_string(value);
 if(!payload||std::strncmp(payload,"app:",4)!=0) return FALSE;
 chm::shell::DropRequest request;request.same_session=true;request.source_exists=true;request.target_is_directory=true;request.target_is_desktop=true;
 if(chm::shell::evaluate_drop(request)!=chm::shell::DropAction::CreateSessionShortcut)return FALSE;
 const std::string action=payload+4;
 const bool persisted=create_desktop_shortcut(action);
 auto*box=GTK_BOX(data);GtkWidget*label=gtk_label_new((std::string("Shortcut: ")+action+(persisted?"  •  Desktop":"  •  session only")).c_str());gtk_widget_set_halign(label,GTK_ALIGN_START);gtk_box_append(box,label);
 if(persisted)set_status("Desktop shortcut created without overwriting an existing file.");else set_status("Desktop folder unavailable or shortcut already exists; kept a session shortcut.");
 return TRUE;
}
void enable_app_drag(GtkWidget*card,const char*action){GtkDragSource*source=gtk_drag_source_new();gtk_drag_source_set_actions(source,GDK_ACTION_COPY);g_signal_connect(source,"prepare",G_CALLBACK(prepare_app_drag),const_cast<char*>(action));gtk_widget_add_controller(card,GTK_EVENT_CONTROLLER(source));}

void open_files_window(){
 auto*state=new NamespaceBrowserState();
 try{state->provider=std::make_unique<chm::namespace_fs::ReadOnlyFilesystemNamespace>(g_get_home_dir());}
 catch(const std::exception&e){set_status(std::string("Read-only file browser unavailable: ")+e.what());delete state;return;}
 GtkWidget*window=gtk_application_window_new(GTK_APPLICATION(g_application_get_default()));gtk_window_set_title(GTK_WINDOW(window),"Files — Read-only namespace");gtk_window_set_default_size(GTK_WINDOW(window),720,520);
 GtkWidget*box=gtk_box_new(GTK_ORIENTATION_VERTICAL,8);gtk_widget_set_margin_start(box,14);gtk_widget_set_margin_end(box,14);gtk_widget_set_margin_top(box,14);gtk_widget_set_margin_bottom(box,14);gtk_window_set_child(GTK_WINDOW(window),box);
 GtkWidget*toolbar=gtk_box_new(GTK_ORIENTATION_HORIZONTAL,8);GtkWidget*back=gtk_button_new_with_label("Back");state->location=gtk_label_new("fs:/");gtk_label_set_xalign(GTK_LABEL(state->location),0.0f);gtk_widget_set_hexpand(state->location,TRUE);gtk_box_append(GTK_BOX(toolbar),back);gtk_box_append(GTK_BOX(toolbar),state->location);gtk_box_append(GTK_BOX(box),toolbar);
 GtkWidget*scroll=gtk_scrolled_window_new();gtk_widget_set_vexpand(scroll,TRUE);state->list=gtk_list_box_new();gtk_list_box_set_selection_mode(GTK_LIST_BOX(state->list),GTK_SELECTION_SINGLE);gtk_scrolled_window_set_child(GTK_SCROLLED_WINDOW(scroll),state->list);gtk_box_append(GTK_BOX(box),scroll);
 state->status=gtk_label_new("Read-only filesystem namespace");gtk_label_set_xalign(GTK_LABEL(state->status),0.0f);gtk_label_set_wrap(GTK_LABEL(state->status),TRUE);gtk_box_append(GTK_BOX(box),state->status);
 g_signal_connect(back,"clicked",G_CALLBACK(namespace_back_clicked),state);g_signal_connect(state->list,"row-activated",G_CALLBACK(namespace_row_activated),state);
 g_object_set_data_full(G_OBJECT(window),"chm-namespace-browser-state",state,[](gpointer v){delete static_cast<NamespaceBrowserState*>(v);});
 render_namespace(state);gtk_window_present(GTK_WINDOW(window));
}

void launch_clicked(GtkButton*, gpointer data) {
  const char* action = static_cast<const char*>(data);
  if (std::strcmp(action, "terminal") == 0) {
    const char* candidates[] = {"x-terminal-emulator", "kgx", "gnome-terminal",
                                "konsole", "xfce4-terminal", nullptr};
    for (size_t i = 0; candidates[i]; ++i) {
      if (spawn_command(candidates[i], nullptr)) {
        set_status("Terminal launched through the host desktop.");
        return;
      }
    }
  } else if (std::strcmp(action, "files") == 0) {
    open_files_window();
    set_status("Read-only filesystem namespace browser opened.");
    return;
  } else if (std::strcmp(action, "browser") == 0) {
    if (spawn_command("xdg-open", "https://www.example.com")) {
      set_status("Browser request delegated to the host URL handler.");
      return;
    }
  } else if (std::strcmp(action, "settings") == 0) {
    if (spawn_command("gnome-control-center", nullptr)) {
      set_status("Host settings opened.");
      return;
    }
  } else if (std::strcmp(action, "dos") == 0) {
    const char* candidates[] = {"dosbox-x", "dosbox", nullptr};
    for (size_t i = 0; candidates[i]; ++i) {
      if (spawn_command(candidates[i], nullptr)) {
        set_status(std::string(candidates[i]) + " launched for DOS applications.");
        return;
      }
    }
  }
  set_status(std::string(action) +
             ": no supported host application is installed.");
}

GtkWidget* action_button(const char* label, const char* action,
                         const char* css_class) {
  GtkWidget* button = gtk_button_new_with_label(label);
  gtk_widget_add_css_class(button, css_class);
  g_signal_connect(button, "clicked", G_CALLBACK(launch_clicked),
                   const_cast<char*>(action));
  return button;
}

GtkWidget* app_card(const char* glyph, const char* title, const char* detail,
                    const char* action, const char* semantic_icon) {
  GtkWidget* card = gtk_box_new(GTK_ORIENTATION_VERTICAL, 8);
  gtk_widget_add_css_class(card, "app-card");
  const char* icon_dir = g_getenv("CHIMERA_ICON_DIR");
  if (!icon_dir || !*icon_dir) icon_dir = "desktop/aurora/icons/generated";
  gchar* icon_path = g_build_filename(icon_dir,
      (std::string(semantic_icon) + ".svg").c_str(), nullptr);
  GtkWidget* icon = nullptr;
  if (g_file_test(icon_path, G_FILE_TEST_IS_REGULAR)) {
    icon = gtk_image_new_from_file(icon_path);
    gtk_image_set_pixel_size(GTK_IMAGE(icon), 64);
    if (gtk_image_get_storage_type(GTK_IMAGE(icon)) == GTK_IMAGE_EMPTY) {
      ++semantic_icon_failures;
      gtk_widget_set_tooltip_text(icon, "Failed to load semantic SVG icon");
    } else {
      gtk_widget_set_tooltip_text(icon, semantic_icon);
    }
  } else {
    ++semantic_icon_failures;
    icon = gtk_label_new(glyph);
    gtk_widget_set_tooltip_text(icon, "Semantic icon unavailable; text fallback");
  }
  g_free(icon_path);
  gtk_widget_add_css_class(icon, "app-glyph");
  GtkWidget* name = gtk_label_new(title);
  gtk_widget_add_css_class(name, "app-name");
  GtkWidget* description = gtk_label_new(detail);
  gtk_label_set_wrap(GTK_LABEL(description), TRUE);
  gtk_widget_add_css_class(description, "app-detail");
  gtk_box_append(GTK_BOX(card), icon);
  gtk_box_append(GTK_BOX(card), name);
  gtk_box_append(GTK_BOX(card), description);
  gtk_box_append(GTK_BOX(card), action_button("Open", action, "accent"));
  enable_app_drag(card, action);
  return card;
}

void install_style() {
  const char* css = R"CSS(
    window { background: #101723; color: #eef4ff; }
    headerbar { background: #172234; color: #f4f7ff; border: 0; min-height: 48px; }
    .sidebar { background: #121d2c; padding: 22px 14px; }
    .brand { color: #8fe5ee; font-weight: 800; padding: 8px 0 22px; }
    .nav-button { background: transparent; color: #d8e2f2; border: 0; border-radius: 10px; padding: 10px; }
    .nav-button:hover { background: #263850; }
    .hero { color: #f2f7ff; font-size: 28px; font-weight: 800; }
    .muted { color: #9fb0c8; }
    .app-card { background: #1b293b; border: 1px solid #31455e; border-radius: 16px; padding: 18px; min-width: 170px; }
    .app-glyph { color: #8fe5ee; font-size: 28px; padding: 8px; }
    .app-name { color: #f4f7ff; font-size: 17px; font-weight: 700; }
    .app-detail { color: #afbdd1; min-height: 48px; }
    button.accent { background: #367c91; color: white; border-radius: 10px; padding: 8px 16px; }
    button.accent:hover { background: #459bb1; }
    .footer { background: #121d2c; padding: 12px 24px; }
    .window-title { font-weight: 700; }
    window.marine { background: #111827; }
    window.marine headerbar { background: #1d293b; }
    window.marine .sidebar { background: #182337; }
    window.marine .brand { color: #91b9ff; }
    window.marine button.accent { background: #2563eb; }
    window.freexp { background: #c9dcf4; color: #15385f; }
    window.freexp headerbar { background: linear-gradient(to bottom, #5c96e6, #174b91); color: white; border-bottom: 2px solid #10376d; }
    window.freexp .sidebar { background: linear-gradient(to bottom, #dceafb, #a6c5eb); }
    window.freexp .brand { color: #123f7a; }
    window.freexp .nav-button { background: #edf5ff; color: #17477f; border: 1px solid #8eadd4; border-radius: 6px; }
    window.freexp .nav-button:hover { background: #ffffff; }
    window.freexp .hero { color: #103d78; }
    window.freexp .muted { color: #315a86; }
    window.freexp .app-card { background: linear-gradient(to bottom, #ffffff, #e6f0ff); border: 1px solid #82a8d5; border-radius: 9px; padding: 18px; }
    window.freexp .app-glyph { color: #1c5ba7; }
    window.freexp .app-name { color: #123d72; }
    window.freexp .app-detail { color: #315a86; }
    window.freexp button.accent { background: linear-gradient(to bottom, #77aaf3, #2d65b2); color: white; border: 1px solid #17488b; border-radius: 6px; }
    window.freexp .footer { background: #d9e8f9; color: #153e70; border-top: 1px solid #8aaed8; }
    window.freexp .freexp-taskbar { background: linear-gradient(to bottom, #3d7ed2, #174a92); padding: 7px 12px; border-top: 1px solid #9bbdf0; }
    window.freexp .freexp-start { background: linear-gradient(to bottom, #7bd45d, #238b27); color: white; border: 1px solid #1d6e20; border-radius: 12px 6px 6px 12px; padding: 6px 18px; font-weight: 800; }
    window.freexp .freexp-quick { background: rgba(255,255,255,0.16); color: white; border: 1px solid rgba(255,255,255,0.35); border-radius: 6px; padding: 6px 12px; }
    window.freexp .freexp-start-menu { background: #e8f1ff; border: 1px solid #285d9c; padding: 12px; }
    window.freexp .freexp-menu-title { color: #153e72; font-weight: 800; padding: 4px; }
    window.freexp .freexp-menu-item { background: #f7fbff; color: #173f70; border: 1px solid #a9c4e6; border-radius: 5px; padding: 7px 12px; }
    window.freewin11 { background: #eef4fc; color: #172b45; }
    window.freewin11 headerbar { background: rgba(247,250,255,.94); color: #142b49; border-bottom: 1px solid #b8cbe2; }
    window.freewin11 .sidebar { background: linear-gradient(180deg,#f5f8ff,#dce9fa); }
    window.freewin11 .brand { color: #155dbb; }
    window.freewin11 .nav-button { background: #e8f1ff; color: #21466f; border: 1px solid #c5d8f0; border-radius: 10px; }
    window.freewin11 .nav-button:hover { background: #d6e8ff; }
    window.freewin11 .hero { color: #173e69; }
    window.freewin11 .muted { color: #506a89; }
    window.freewin11 .app-card { background: rgba(255,255,255,.88); border: 1px solid #c5d7ec; border-radius: 16px; }
    window.freewin11 .app-glyph { color: #176bd1; }
    window.freewin11 .app-name { color: #193c63; }
    window.freewin11 .app-detail { color: #526b88; }
    window.freewin11 button.accent { background: #176bd1; color: white; border-radius: 10px; }
    window.freewin11 .footer { background: #e2edf9; color: #24476c; }
    window.freewin11 .freewin11-taskbar { background: rgba(238,245,255,.92); border-top: 1px solid #bdcfe4; padding: 7px 12px; }
    window.freewin11 .freewin11-start { background: #176bd1; color: white; border: 0; border-radius: 10px; padding: 7px 18px; font-weight: 700; }
    window.freewin11 .freewin11-quick { background: #f7faff; color: #24476c; border: 1px solid #c5d7ec; border-radius: 8px; padding: 7px 12px; }
    window.freewin11 .freewin11-menu { background: #f7faff; border: 1px solid #c5d7ec; border-radius: 14px; padding: 12px; }
    window.freewin11 .freewin11-menu-item { background: #ffffff; color: #24476c; border: 1px solid #c5d7ec; border-radius: 9px; padding: 8px 12px; }
    window.freewin11 .freewin11-menu-item:hover { background: #e5f0ff; }
  )CSS";
  GdkDisplay* display = gdk_display_get_default();
  if (!display) return;
  GtkCssProvider* provider = gtk_css_provider_new();
#if GTK_CHECK_VERSION(4, 12, 0)
  gtk_css_provider_load_from_string(provider, css);
#else
  gtk_css_provider_load_from_data(provider, css, -1);
#endif
  gtk_style_context_add_provider_for_display(
      display, GTK_STYLE_PROVIDER(provider), GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
  g_object_unref(provider);
}

void activate(GtkApplication* app, gpointer) {
  install_style();
  GtkWidget* window = gtk_application_window_new(app);
  gtk_window_set_title(GTK_WINDOW(window), desktop_name());
  int display_width=1280,display_height=800;
  GdkDisplay* active_display=gdk_display_get_default();
  GListModel* monitors=active_display?gdk_display_get_monitors(active_display):nullptr;
  if(monitors&&g_list_model_get_n_items(monitors)>0){auto*monitor=GDK_MONITOR(g_list_model_get_item(monitors,0));GdkRectangle geometry{};gdk_monitor_get_geometry(monitor,&geometry);if(geometry.width<1280||geometry.height<800){display_width=800;display_height=600;}g_object_unref(monitor);}
  gtk_window_set_default_size(GTK_WINDOW(window), display_width, display_height);
  const bool marine = std::strcmp(desktop_id, "marine") == 0;
  const bool freexp = std::strcmp(desktop_id, "freexp") == 0;
  const bool freewin11 = std::strcmp(desktop_id, "freewin11") == 0;
  gtk_widget_add_css_class(window, marine ? "marine" : (freexp ? "freexp" : (freewin11 ? "freewin11" : "aurora")));

  GtkWidget* root = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
  gtk_window_set_child(GTK_WINDOW(window), root);
  GtkWidget* header = gtk_header_bar_new();
  GtkWidget* title = gtk_label_new(desktop_name());
  gtk_widget_add_css_class(title, "window-title");
  gtk_header_bar_set_title_widget(GTK_HEADER_BAR(header), title);
  gtk_header_bar_set_show_title_buttons(GTK_HEADER_BAR(header), TRUE);
  gtk_box_append(GTK_BOX(root), header);

  GtkWidget* body = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
  gtk_widget_set_vexpand(body, TRUE);
  gtk_box_append(GTK_BOX(root), body);
  GtkWidget* sidebar = gtk_box_new(GTK_ORIENTATION_VERTICAL, 10);
  gtk_widget_add_css_class(sidebar, "sidebar");
  gtk_widget_set_size_request(sidebar, 220, -1);
  gtk_box_append(GTK_BOX(body), sidebar);
  GtkWidget* brand = gtk_label_new(marine ? "MARINE  •  WORKSPACE" :
      (freexp ? "FREEXP  •  CLASSIC WORKSPACE" : (freewin11 ? "FREEWIN11  •  MODERN WORKSPACE" : "AURORA  •  WORKSPACE")));
  gtk_widget_add_css_class(brand, "brand");
  gtk_box_append(GTK_BOX(sidebar), brand);
  for (const char* item : {"Overview", "Applications", "Files", "Settings",
                           "Devices", "Accessibility"}) {
    GtkWidget* nav = gtk_button_new_with_label(item);
    gtk_widget_add_css_class(nav, "nav-button");
    gtk_box_append(GTK_BOX(sidebar), nav);
  }
  GtkWidget* spacer = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
  gtk_widget_set_vexpand(spacer, TRUE);
  gtk_box_append(GTK_BOX(sidebar), spacer);
  GtkWidget* side_status = gtk_label_new("Native shell session");
  gtk_widget_add_css_class(side_status, "muted");
  gtk_box_append(GTK_BOX(sidebar), side_status);

  GtkWidget* content = gtk_box_new(GTK_ORIENTATION_VERTICAL, 18);
  gtk_widget_set_hexpand(content, TRUE);
  gtk_widget_set_margin_top(content, 28);
  gtk_widget_set_margin_bottom(content, 24);
  gtk_widget_set_margin_start(content, 30);
  gtk_widget_set_margin_end(content, 30);
  gtk_box_append(GTK_BOX(body), content);
  GtkWidget* heading = gtk_label_new(marine ? "Your workspace, at a glance" :
      (freexp ? "Welcome back to your desktop" : (freewin11 ? "A familiar, focused workspace" : "A calmer place to work")));
  gtk_widget_set_halign(heading, GTK_ALIGN_START);
  gtk_widget_add_css_class(heading, "hero");
  gtk_box_append(GTK_BOX(content), heading);
  GtkWidget* subtitle = gtk_label_new(freexp
      ? "FreeXP classic shell • Start menu, taskbar and DOS application shortcut"
      : (freewin11
          ? "FreeWin11 desktop personality • Fluent-inspired launcher and host application shortcuts"
          : "Native GTK4 shell • launches delegate to installed host services"));
  gtk_widget_set_halign(subtitle, GTK_ALIGN_START);
  gtk_widget_add_css_class(subtitle, "muted");
  gtk_box_append(GTK_BOX(content), subtitle);
  GtkWidget* search_entry=gtk_search_entry_new();
  gtk_search_entry_set_placeholder_text(GTK_SEARCH_ENTRY(search_entry),"Search files and folders…");
  gtk_box_append(GTK_BOX(content),search_entry);
  GtkWidget* search_result=gtk_label_new("Search files and folders in your home directory.");
  gtk_label_set_xalign(GTK_LABEL(search_result),0.0f);gtk_label_set_wrap(GTK_LABEL(search_result),TRUE);
  gtk_box_append(GTK_BOX(content),search_result);
  auto* search_state=new SearchUiState{GTK_LABEL(search_result)};
  g_object_set_data_full(G_OBJECT(window),"chm-search-state",search_state,[](gpointer p){delete static_cast<SearchUiState*>(p);});
  g_signal_connect(search_entry,"search-changed",G_CALLBACK(search_changed),search_state);
  GtkWidget* shortcuts=gtk_box_new(GTK_ORIENTATION_VERTICAL,4);
  gtk_widget_add_css_class(shortcuts,"muted");
  GtkWidget* shortcuts_title=gtk_label_new("Session shortcuts — drag an app card here");
  gtk_label_set_xalign(GTK_LABEL(shortcuts_title),0.0f);gtk_box_append(GTK_BOX(shortcuts),shortcuts_title);
  GtkDropTarget* shortcut_drop=gtk_drop_target_new(G_TYPE_STRING,GDK_ACTION_COPY);
  g_signal_connect(shortcut_drop,"drop",G_CALLBACK(accept_shortcut_drop),shortcuts);
  gtk_widget_add_controller(shortcuts,GTK_EVENT_CONTROLLER(shortcut_drop));
  gtk_box_append(GTK_BOX(content),shortcuts);

  GtkWidget* grid = gtk_grid_new();
  gtk_grid_set_row_spacing(GTK_GRID(grid), 16);
  gtk_grid_set_column_spacing(GTK_GRID(grid), 16);
  gtk_widget_set_vexpand(grid, TRUE);
  gtk_box_append(GTK_BOX(content), grid);
  gtk_grid_attach(GTK_GRID(grid), app_card("⌘", "Terminal",
      "Run commands using an installed terminal emulator.", "terminal", "terminal"), 0, 0, 1, 1);
  gtk_grid_attach(GTK_GRID(grid), app_card("▣", "Files",
      "Open your home folder with the host file handler.", "files", "aurora-files"), 1, 0, 1, 1);
  gtk_grid_attach(GTK_GRID(grid), app_card("◎", "Web",
      "Open a URL using the configured browser handler.", "browser", "chromium"), 2, 0, 1, 1);
  gtk_grid_attach(GTK_GRID(grid), app_card("⚙", "Settings",
      "Open host settings when the provider is installed.", "settings", "settings"), 0, 1, 1, 1);
  if (freexp) {
    gtk_grid_attach(GTK_GRID(grid), app_card("▣", "DOS Applications",
        "Launch DOSBox or DOSBox-X when an emulator provider is installed.",
        "dos", "terminal"), 1, 1, 1, 1);
  }

  if (freexp || freewin11) {
    GtkWidget* taskbar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 10);
    gtk_widget_add_css_class(taskbar, freewin11 ? "freewin11-taskbar" : "freexp-taskbar");
    GtkWidget* start_button = gtk_menu_button_new();
    gtk_menu_button_set_label(GTK_MENU_BUTTON(start_button), "Start");
    gtk_widget_add_css_class(start_button, freewin11 ? "freewin11-start" : "freexp-start");
    GtkWidget* popover = gtk_popover_new();
    GtkWidget* start_menu = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
    gtk_widget_add_css_class(start_menu, freewin11 ? "freewin11-menu" : "freexp-start-menu");
    GtkWidget* menu_title = gtk_label_new("All Programs");
    gtk_widget_add_css_class(menu_title, freewin11 ? "muted" : "freexp-menu-title");
    gtk_box_append(GTK_BOX(start_menu), menu_title);
    gtk_box_append(GTK_BOX(start_menu), action_button("Terminal", "terminal", freewin11 ? "freewin11-menu-item" : "freexp-menu-item"));
    gtk_box_append(GTK_BOX(start_menu), action_button("File Explorer", "files", freewin11 ? "freewin11-menu-item" : "freexp-menu-item"));
    gtk_box_append(GTK_BOX(start_menu), action_button("Internet", "browser", freewin11 ? "freewin11-menu-item" : "freexp-menu-item"));
    gtk_box_append(GTK_BOX(start_menu), action_button("Control Panel", "settings", freewin11 ? "freewin11-menu-item" : "freexp-menu-item"));
    if (freexp) gtk_box_append(GTK_BOX(start_menu), action_button("DOS Applications", "dos", "freexp-menu-item"));
    else gtk_box_append(GTK_BOX(start_menu), action_button("Quick Settings", "settings", "freewin11-quick"));
    gtk_popover_set_child(GTK_POPOVER(popover), start_menu);
    gtk_menu_button_set_popover(GTK_MENU_BUTTON(start_button), popover);
    GtkEventController* hover=gtk_event_controller_motion_new();
    g_signal_connect(hover,"enter",G_CALLBACK(taskbar_hover_enter),start_button);
    g_signal_connect(hover,"leave",G_CALLBACK(taskbar_hover_leave),start_button);
    gtk_widget_add_controller(start_button,hover);
    gtk_box_append(GTK_BOX(taskbar), start_button);
    gtk_box_append(GTK_BOX(taskbar), action_button("Files", "files", freewin11 ? "freewin11-quick" : "freexp-quick"));
    gtk_box_append(GTK_BOX(taskbar), action_button("Terminal", "terminal", freewin11 ? "freewin11-quick" : "freexp-quick"));
    gtk_box_append(GTK_BOX(taskbar), action_button("Web", "browser", freewin11 ? "freewin11-quick" : "freexp-quick"));
    GtkWidget* taskbar_spacer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    gtk_widget_set_hexpand(taskbar_spacer, TRUE);
    gtk_box_append(GTK_BOX(taskbar), taskbar_spacer);
    GtkWidget* taskbar_status = gtk_label_new(freewin11 ? "Chimera II  •  FreeWin11" : "Chimera II  •  FreeXP");
    gtk_widget_add_css_class(taskbar_status, freewin11 ? "muted" : "freexp-menu-title");
    gtk_box_append(GTK_BOX(taskbar), taskbar_status);
    gtk_box_append(GTK_BOX(root), taskbar);
  }

  GtkWidget* footer = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
  gtk_widget_add_css_class(footer, "footer");
  status_label = GTK_LABEL(gtk_label_new(
      "Ready. This GTK shell is not evidence of Koronos USERSPACE READY."));
  gtk_label_set_xalign(status_label, 0.0f);
  gtk_label_set_wrap(status_label, TRUE);
  gtk_box_append(GTK_BOX(footer), GTK_WIDGET(status_label));
  gtk_box_append(GTK_BOX(root), footer);
  GFile* home=g_file_new_for_path(g_get_home_dir());GError* monitor_error=nullptr;
  GFileMonitor* monitor=g_file_monitor_directory(home,G_FILE_MONITOR_WATCH_MOVES,nullptr,&monitor_error);
  g_object_unref(home);
  if(monitor){g_signal_connect(monitor,"changed",G_CALLBACK(home_changed),nullptr);g_object_set_data_full(G_OBJECT(window),"chm-home-change-monitor",monitor,g_object_unref);}
  if(monitor_error){g_warning("Home change notifications unavailable: %s",monitor_error->message);g_error_free(monitor_error);}
  gtk_window_present(GTK_WINDOW(window));
  if (self_test) g_idle_add([](gpointer data) -> gboolean {
    g_application_quit(G_APPLICATION(data));
    return G_SOURCE_REMOVE;
  }, app);
}
}  // namespace

int main(int argc, char** argv) {
  for (int i = 1; i < argc; ++i) {
    if (std::strncmp(argv[i], "--desktop=", 10) == 0) {
      const char* value = argv[i] + 10;
      if (std::strcmp(value, "aurora") == 0 || std::strcmp(value, "marine") == 0 ||
          std::strcmp(value, "freexp") == 0 || std::strcmp(value, "freewin11") == 0)
        desktop_id = value;
      else {
        g_printerr("Unknown desktop '%s'; use aurora, marine, freexp or freewin11.\n", value);
        return 2;
      }
    } else if (std::strcmp(argv[i], "--self-test") == 0) {
      self_test = true;
    } else {
      g_printerr("Usage: %s [--desktop=aurora|marine|freexp|freewin11] [--self-test]\n", argv[0]);
      return 2;
    }
  }
  GtkApplication* app = gtk_application_new(
      "org.chimera.desktop.shell", G_APPLICATION_NON_UNIQUE);
  g_signal_connect(app, "activate", G_CALLBACK(activate), nullptr);
  char* app_argv[] = {argv[0], nullptr};
  const int result = g_application_run(G_APPLICATION(app), 1, app_argv);
  g_object_unref(app);
  if (self_test && semantic_icon_failures != 0) {
    g_printerr("Semantic SVG icon load failures: %d\\n", semantic_icon_failures);
    return 3;
  }
  return result;
}
