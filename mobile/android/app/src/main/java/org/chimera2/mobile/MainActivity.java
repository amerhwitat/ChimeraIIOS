package org.chimera2.mobile;

import android.app.Activity;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.nsd.NsdManager;
import android.net.nsd.NsdServiceInfo;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.provider.Settings;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import org.json.JSONObject;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Functional Android entry screen; VPN/proxy changes remain in Android settings. */
public final class MainActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private TextView output, status;
    private EditText searchQuery;
    private NsdManager nsd;
    private NsdManager.DiscoveryListener discovery;
    private WifiManager.MulticastLock multicastLock;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        nsd = (NsdManager)getSystemService(NSD_SERVICE);
        LinearLayout page = new LinearLayout(this); page.setOrientation(LinearLayout.VERTICAL); page.setPadding(24,24,24,24);
        ScrollView scroll = new ScrollView(this); scroll.addView(page);
        TextView title = new TextView(this); title.setText("Chimera II OS Mobile"); title.setTextSize(25); page.addView(title);
        status = new TextView(this); status.setText("Ready • Network diagnostics are user initiated"); page.addView(status);
        add(page,"Check internet + public IP / ISP",this::checkInternet);
        searchQuery=new EditText(this); searchQuery.setSingleLine(true); searchQuery.setImeOptions(android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH); searchQuery.setHint("Search the internet"); searchQuery.setOnEditorActionListener((v,actionId,event)->{ if(actionId==android.view.inputmethod.EditorInfo.IME_ACTION_SEARCH) { searchWeb(); return true; } return false; }); page.addView(searchQuery);
        add(page,"Search the web",this::searchWeb);
        add(page,"Open browser",()->{ try { startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse("https://www.google.com/"))); } catch(RuntimeException e) { output.setText("No browser is available: "+e.getMessage()); } });
        add(page,"Discover local Chimera nodes",this::discover);
        add(page,"Stop node discovery",this::stopDiscovery);
        add(page,"Android network settings",()->settings(Settings.ACTION_WIRELESS_SETTINGS));
        add(page,"Wi-Fi / proxy settings",()->settings(Settings.ACTION_WIFI_SETTINGS));
        add(page,"VPN settings",()->settings(Settings.ACTION_VPN_SETTINGS));
        add(page,"System settings",()->settings(Settings.ACTION_SETTINGS));
        output = new TextView(this); output.setTextIsSelectable(true); output.setText("Select a working control. Public IP lookup sends your IP to ipinfo.io only after consent by tapping the diagnostic."); output.setPadding(12,18,12,18); page.addView(output);
        setContentView(scroll);
    }
    private void add(LinearLayout page,String label,Runnable action) {
        Button b=new Button(this); b.setText(label); b.setAllCaps(false); b.setOnClickListener(v->{ status.setText(label+" …"); try { action.run(); } catch(RuntimeException e) { output.setText(label+" failed: "+e.getClass().getSimpleName()+": "+e.getMessage()); status.setText("Control failed"); } }); page.addView(b);
    }
    private void settings(String action) { try { startActivity(new Intent(action)); } catch(Exception e) { try { startActivity(new Intent(Settings.ACTION_SETTINGS)); } catch(Exception fallback) { output.setText("Unable to open Android settings: "+fallback.getMessage()); } } }
    private void searchWeb() {
        String query=searchQuery.getText().toString().trim();
        if(query.isEmpty()) { output.setText("Enter a search phrase first."); searchQuery.requestFocus(); return; }
        String url="https://www.google.com/search?q="+android.net.Uri.encode(query);
        try { startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse(url))); }
        catch(Exception e) { output.setText("No browser is available to open the search: "+e.getMessage()); }
    }
    private void checkInternet() {
        status.setText("Checking network, public IP and ISP…");
        try { worker.execute(()->{
          try {
            StringBuilder result=new StringBuilder();
            try {
                ConnectivityManager cm=(ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
                Network n=cm.getActiveNetwork(); NetworkCapabilities c=n==null?null:cm.getNetworkCapabilities(n);
                result.append("Android validated internet: ").append(c!=null&&c.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED));
                result.append("\nCaptive portal reported: ").append(c!=null&&c.hasCapability(NetworkCapabilities.NET_CAPABILITY_CAPTIVE_PORTAL));
            } catch(Exception e) { result.append("Network state: ").append(e.getMessage()); }
            for (String host : new String[]{"ipinfo.io","connectivitycheck.gstatic.com","www.cloudflare.com"}) {
                try {
                    StringBuilder addresses=new StringBuilder();
                    for (java.net.InetAddress address : java.net.InetAddress.getAllByName(host)) { if (addresses.length()>0) addresses.append(", "); addresses.append(address.getHostAddress()); }
                    result.append("\\nDNS ").append(host).append(": ").append(addresses);
                } catch(Exception e) { result.append("\\nDNS ").append(host).append(" failed: ").append(e.getClass().getSimpleName()); }
            }
            try {
                HttpURLConnection c=(HttpURLConnection)new URL("https://connectivitycheck.gstatic.com/generate_204").openConnection();
                c.setConnectTimeout(7000); c.setReadTimeout(7000); result.append("\nHTTPS reachability: HTTP ").append(c.getResponseCode()); c.disconnect();
            } catch(Exception e) { result.append("\nHTTPS reachability failed: ").append(e.getClass().getSimpleName()).append(": ").append(e.getMessage()); }
            try {
                HttpURLConnection c=(HttpURLConnection)new URL("https://www.cloudflare.com/cdn-cgi/trace").openConnection();
                c.setConnectTimeout(7000); c.setReadTimeout(7000); result.append("\\nCloudflare HTTPS: HTTP ").append(c.getResponseCode()); c.disconnect();
            } catch(Exception e) { result.append("\\nCloudflare HTTPS failed: ").append(e.getClass().getSimpleName()).append(": ").append(e.getMessage()); }
            try {
                HttpURLConnection c=(HttpURLConnection)new URL("https://ipinfo.io/json").openConnection();
                c.setConnectTimeout(8000); c.setReadTimeout(8000); c.setRequestProperty("Accept","application/json");
                StringBuilder body=new StringBuilder(); try(java.io.BufferedReader r=new java.io.BufferedReader(new java.io.InputStreamReader(c.getInputStream()))) { String line; while((line=r.readLine())!=null) body.append(line); }
                JSONObject j=new JSONObject(body.toString());
                result.append("\nPublic IP: ").append(j.optString("ip","unavailable"));
                result.append("\nISP / ASN: ").append(j.optString("org","unavailable"));
                result.append("\nApproximate region: ").append(j.optString("city","")).append(", ").append(j.optString("region","")).append(", ").append(j.optString("country",""));
                c.disconnect();
            } catch(Exception e) { result.append("\nPublic IP / ISP lookup failed: ").append(e.getClass().getSimpleName()).append(": ").append(e.getMessage()); }
            result.append("\n\nA failed request alone does not prove ISP blocking. Compare DNS and HTTPS on another network. VPN/proxy configuration is available in Android settings. The lookup shares your public IP with ipinfo.io.");
            runOnUiThread(()->{ output.setText(result.toString()); status.setText("Diagnostics completed"); });
          } catch(Exception e) { runOnUiThread(()->{ output.setText("Diagnostics failed: "+e.getClass().getSimpleName()+": "+e.getMessage()); status.setText("Control failed"); }); }
        }); } catch(RuntimeException e) { output.setText("Could not start diagnostics: "+e.getMessage()); status.setText("Control failed"); }
    }
    private void discover() {
        stopDiscovery();
        discovery=new NsdManager.DiscoveryListener() {
            @Override public void onDiscoveryStarted(String type) { runOnUiThread(()->status.setText("Discovering local _chimera-node._tcp peers…")); }
            @Override public void onServiceFound(NsdServiceInfo info) {
                nsd.resolveService(info,new NsdManager.ResolveListener() {
                    @Override public void onResolveFailed(NsdServiceInfo s,int code) {}
                    @Override public void onServiceResolved(NsdServiceInfo s) { runOnUiThread(()->output.append("\n"+s.getServiceName()+" — "+(s.getHost()==null?"?":s.getHost().getHostAddress())+":"+s.getPort())); }
                });
            }
            @Override public void onServiceLost(NsdServiceInfo info) {}
            @Override public void onDiscoveryStopped(String type) {}
            @Override public void onStartDiscoveryFailed(String type,int code) { runOnUiThread(()->status.setText("LAN discovery failed: "+code)); stopDiscovery(); }
            @Override public void onStopDiscoveryFailed(String type,int code) { runOnUiThread(()->status.setText("Stop discovery failed: "+code)); }
        };
        try {
            WifiManager wifi=(WifiManager)getApplicationContext().getSystemService(WIFI_SERVICE);
            multicastLock=wifi.createMulticastLock("chimera-node-discovery");
            multicastLock.setReferenceCounted(false);
            multicastLock.acquire();
            nsd.discoverServices("_chimera-node._tcp.",NsdManager.PROTOCOL_DNS_SD,discovery);
        }
        catch(Exception e) { if(multicastLock!=null) { try { if(multicastLock.isHeld()) multicastLock.release(); } catch(Exception ignored) {} multicastLock=null; } output.setText("LAN discovery unavailable: "+e.getMessage()); status.setText("Discovery unavailable"); }
    }
    private void stopDiscovery() { if(discovery!=null) { try { nsd.stopServiceDiscovery(discovery); } catch(Exception ignored) {} discovery=null; } if(multicastLock!=null) { try { if(multicastLock.isHeld()) multicastLock.release(); } catch(Exception ignored) {} multicastLock=null; } }
    @Override protected void onDestroy() { stopDiscovery(); worker.shutdownNow(); super.onDestroy(); }
}
