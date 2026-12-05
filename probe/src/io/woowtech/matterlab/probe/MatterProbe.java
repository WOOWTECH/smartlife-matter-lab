package io.woowtech.matterlab.probe;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.net.nsd.NsdManager;
import android.net.nsd.NsdServiceInfo;
import android.net.wifi.WifiManager;
import android.widget.TextView;
import org.json.JSONObject;
import org.json.JSONArray;
import java.io.FileOutputStream;
import java.net.*;
import java.util.*;

/** Discover the real Hub and probe its advertised addresses; never commissions. */
public class MatterProbe extends Activity {
    private final JSONObject result = new JSONObject();
    private final JSONArray services = new JSONArray();
    private final Set<String> seen = new HashSet<>();
    private NsdManager manager;
    private WifiManager.MulticastLock lock;
    private NsdManager.DiscoveryListener listener;

    private synchronized void set(String key, Object value) {
        try { result.put(key, value); save(); } catch (Exception ignored) {}
    }
    private synchronized void save() {
        try (FileOutputStream f = openFileOutput("matter-probe.json", MODE_PRIVATE)) {
            f.write(result.toString(2).getBytes("UTF-8"));
        } catch (Exception ignored) {}
    }
    private void resolved(NsdServiceInfo info) {
        new Thread(() -> {
            try {
                JSONObject service = new JSONObject();
                service.put("name", info.getServiceName());
                service.put("port", info.getPort());
                JSONObject txt = new JSONObject();
                for (String key : Arrays.asList("CM", "D", "VP", "DT")) {
                    byte[] value = info.getAttributes().get(key);
                    if (value != null) txt.put(key, new String(value, "UTF-8"));
                }
                service.put("public_discovery_txt", txt);
                JSONArray addresses = new JSONArray();
                for (InetAddress address : info.getHostAddresses()) {
                    JSONObject probe = new JSONObject();
                    probe.put("address", address.getHostAddress());
                    probe.put("link_local", address.isLinkLocalAddress());
                    probe.put("ipv6", address instanceof Inet6Address);
                    // Dedicated echo endpoint on the same host, not Matter traffic.
                    try (DatagramSocket udp = new DatagramSocket()) {
                        udp.setSoTimeout(3000);
                        byte[] payload = "WOOW_IPV6_UDP".getBytes("UTF-8");
                        udp.send(new DatagramPacket(payload, payload.length, address, 18889));
                        DatagramPacket reply = new DatagramPacket(new byte[128], 128);
                        udp.receive(reply);
                        probe.put("host_udp_echo", new String(reply.getData(), 0, reply.getLength(), "UTF-8").equals("WOOW_IPV6_UDP"));
                    } catch (Exception e) {
                        probe.put("host_udp_echo", false);
                        probe.put("error", e.getClass().getSimpleName() + ": " + e.getMessage());
                    }
                    addresses.put(probe);
                }
                service.put("addresses", addresses);
                synchronized (this) { services.put(service); set("services", services); }
            } catch (Exception e) { set("resolve_processing_error", e.getClass().getSimpleName()); }
        }).start();
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        TextView view = new TextView(this);
        view.setText("Discovering actual Matter commissionable nodes.\nThis probe does not pair devices.");
        setContentView(view);
        set("completed", false);
        String serviceType = getIntent().getStringExtra("service_type");
        if (serviceType == null) serviceType = "_matterc._udp.";
        set("service_type", serviceType);
        set("services", services);
        try {
            WifiManager wifi = (WifiManager) getApplicationContext().getSystemService(WIFI_SERVICE);
            lock = wifi.createMulticastLock("woow-real-matter-discovery");
            lock.setReferenceCounted(false); lock.acquire();
            manager = (NsdManager) getSystemService(NSD_SERVICE);
            listener = new NsdManager.DiscoveryListener() {
                public void onDiscoveryStarted(String type) { set("discovery_started", true); }
                public void onStartDiscoveryFailed(String type, int code) { set("discovery_error", code); }
                public void onStopDiscoveryFailed(String type, int code) { set("stop_error", code); }
                public void onDiscoveryStopped(String type) {}
                public void onServiceLost(NsdServiceInfo info) {}
                public void onServiceFound(NsdServiceInfo info) {
                    if (!seen.add(info.getServiceName())) return;
                    set("service_found", true);
                    manager.resolveService(info, new NsdManager.ResolveListener() {
                        public void onResolveFailed(NsdServiceInfo value, int code) { set("resolve_error", code); }
                        public void onServiceResolved(NsdServiceInfo value) { resolved(value); }
                    });
                }
            };
            manager.discoverServices(serviceType, NsdManager.PROTOCOL_DNS_SD, listener);
        } catch (Exception e) { set("error", e.getClass().getSimpleName()); }
        new Handler(getMainLooper()).postDelayed(() -> {
            try { manager.stopServiceDiscovery(listener); } catch (Exception ignored) {}
            if (lock != null && lock.isHeld()) lock.release();
            set("completed", true);
        }, 25000);
    }
}
