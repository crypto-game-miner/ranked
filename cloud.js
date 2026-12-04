import {initializeApp} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js";
import {getAuth,GoogleAuthProvider,signInWithPopup,signOut,onAuthStateChanged} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-auth.js";
import {getFirestore,doc,getDoc,setDoc} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js";
const cfg = window.FIREBASE_CONFIG;
if (cfg && cfg.apiKey) {
  const auth = getAuth(initializeApp(cfg)), db = getFirestore();
  let user = null, timer;
  window.Cloud = {
    get user() { return user; },
    login: () => signInWithPopup(auth, new GoogleAuthProvider()).catch(e => console.warn(e)),
    logout: () => signOut(auth),
    push() {
      if (!user) return;
      clearTimeout(timer);
      timer = setTimeout(() => {
        const d = window.getLocal();
        setDoc(doc(db, "users", user.uid), {...d, ts: +localStorage.getItem("rp_ts") || Date.now()}).catch(e => console.warn(e));
      }, 1200);
    }
  };
  onAuthStateChanged(auth, async u => {
    user = u;
    if (u) {
      try {
        const snap = await getDoc(doc(db, "users", u.uid));
        const local = +localStorage.getItem("rp_ts") || 0;
        if (snap.exists() && snap.data().ts > local) window.onCloudData(snap.data());
        else window.Cloud.push();
      } catch (e) { console.warn(e); }
    }
    window.accUI && window.accUI();
  });
  window.accUI && window.accUI();
}
