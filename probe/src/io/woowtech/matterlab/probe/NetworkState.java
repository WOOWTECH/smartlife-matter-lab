package io.woowtech.matterlab.probe;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.wifi.WifiManager;
import android.os.Bundle;

/** One read-only network observation using public APIs; never emits network identifiers. */
@SuppressWarnings("deprecation")
public final class NetworkState extends Instrumentation {
    private static final String[] BOOLEAN_FIELDS = {
        "wifi_enabled", "active_wifi", "active_ethernet", "active_cellular",
        "active_vpn", "active_internet", "active_validated", "any_wifi",
        "wifi_internet", "wifi_validated", "completed"
    };

    @Override public void onCreate(Bundle arguments) {
        super.onCreate(arguments);
        start();
    }

    @Override public void onStart() {
        Bundle result;
        int resultCode = Activity.RESULT_OK;
        try {
            result = readSnapshot();
        } catch (Exception error) {
            // Discard a partial observation. Only the exception class is public.
            result = emptyResult();
            result.putString("error", error.getClass().getSimpleName());
            resultCode = Activity.RESULT_CANCELED;
        }
        result.putBoolean("completed", true);
        finish(resultCode, result);
    }

    private Bundle readSnapshot() {
        Bundle result = emptyResult();
        Context context = getTargetContext();
        Context application = context.getApplicationContext();
        if (application != null) context = application;
        WifiManager wifi = (WifiManager) context.getSystemService(Context.WIFI_SERVICE);
        result.putBoolean("wifi_enabled", wifi != null && wifi.isWifiEnabled());

        ConnectivityManager connectivity = (ConnectivityManager)
                context.getSystemService(Context.CONNECTIVITY_SERVICE);
        if (connectivity == null) return result;

        Network active = connectivity.getActiveNetwork();
        NetworkCapabilities activeCapabilities = active == null ? null
                : connectivity.getNetworkCapabilities(active);
        result.putBoolean("active_wifi", hasTransport(activeCapabilities,
                NetworkCapabilities.TRANSPORT_WIFI));
        result.putBoolean("active_ethernet", hasTransport(activeCapabilities,
                NetworkCapabilities.TRANSPORT_ETHERNET));
        result.putBoolean("active_cellular", hasTransport(activeCapabilities,
                NetworkCapabilities.TRANSPORT_CELLULAR));
        result.putBoolean("active_vpn", hasTransport(activeCapabilities,
                NetworkCapabilities.TRANSPORT_VPN));
        result.putBoolean("active_internet", hasCapability(activeCapabilities,
                NetworkCapabilities.NET_CAPABILITY_INTERNET));
        result.putBoolean("active_validated", hasCapability(activeCapabilities,
                NetworkCapabilities.NET_CAPABILITY_VALIDATED));

        // These fields are ORs across Wi-Fi transports, not just the active network.
        boolean anyWifi = false;
        boolean wifiInternet = false;
        boolean wifiValidated = false;
        Network[] networks = connectivity.getAllNetworks();
        if (networks != null) {
            for (Network network : networks) {
                if (network == null) continue;
                NetworkCapabilities capabilities = connectivity.getNetworkCapabilities(network);
                if (!hasTransport(capabilities, NetworkCapabilities.TRANSPORT_WIFI)) continue;
                anyWifi = true;
                wifiInternet |= hasCapability(capabilities,
                        NetworkCapabilities.NET_CAPABILITY_INTERNET);
                wifiValidated |= hasCapability(capabilities,
                        NetworkCapabilities.NET_CAPABILITY_VALIDATED);
            }
        }
        result.putBoolean("any_wifi", anyWifi);
        result.putBoolean("wifi_internet", wifiInternet);
        result.putBoolean("wifi_validated", wifiValidated);
        return result;
    }

    private static Bundle emptyResult() {
        Bundle result = new Bundle();
        for (String field : BOOLEAN_FIELDS) result.putBoolean(field, false);
        return result;
    }

    private static boolean hasTransport(NetworkCapabilities capabilities, int transport) {
        return capabilities != null && capabilities.hasTransport(transport);
    }

    private static boolean hasCapability(NetworkCapabilities capabilities, int capability) {
        return capabilities != null && capabilities.hasCapability(capability);
    }
}
