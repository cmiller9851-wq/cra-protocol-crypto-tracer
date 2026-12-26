import React, { useState } from "react";
import { Button, StyleSheet, Text, View } from "react-native";
import { CameraView, useCameraPermissions } from "expo-camera";
import { Palette } from "./theme";

type Props = {
  colors: Palette;
  onScan: (value: string) => void;
  onClose: () => void;
};

export function QrScanner({ colors, onScan, onClose }: Props) {
  const [permission, requestPermission] = useCameraPermissions();
  const [locked, setLocked] = useState(false);

  if (!permission) {
    return <Text style={{ color: colors.text }}>Checking camera permission…</Text>;
  }
  if (!permission.granted) {
    return (
      <View style={styles.box}>
        <Text style={{ color: colors.text, marginBottom: 12 }}>
          Camera access is used only to scan public wallet addresses and transaction hashes.
        </Text>
        <Button title="Allow camera" onPress={requestPermission} />
        <Button title="Cancel" onPress={onClose} />
      </View>
    );
  }

  return (
    <View style={styles.scanner}>
      <CameraView
        style={StyleSheet.absoluteFill}
        barcodeScannerSettings={{ barcodeTypes: ["qr"] }}
        onBarcodeScanned={({ data }) => {
          if (locked) return;
          setLocked(true);
          onScan(data);
        }}
      />
      <View style={styles.overlay}>
        <Text style={styles.hint}>Scan a public address or transaction QR</Text>
        <Button title="Close scanner" onPress={onClose} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { padding: 16 },
  scanner: { height: 320, borderRadius: 16, overflow: "hidden" },
  overlay: {
    position: "absolute",
    bottom: 12,
    left: 12,
    right: 12,
    backgroundColor: "rgba(0,0,0,0.55)",
    padding: 8,
    borderRadius: 8,
  },
  hint: { color: "#fff", marginBottom: 8 },
});
