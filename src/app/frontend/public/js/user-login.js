// shared "does a user row exist for this email yet" flow — used in every environment
const loadingView = document.getElementById('loading-view');
const usernameView = document.getElementById('username-view');
const welcomeView = document.getElementById('welcome-view');
const newHouseView = document.getElementById('new-house-view');
const houseView = document.getElementById('house-view');
const brandHeader = document.querySelector('.screen > header');
const welcome = document.getElementById('welcome');
const avatar = document.getElementById('avatar');
const form = document.getElementById('username-form');
const usernameInput = document.getElementById('username');
const usernameError = document.getElementById('username-error');
const usernameSubmit = document.getElementById('username-submit');
const housesHead = document.getElementById('houses-head');
const housesMessage = document.getElementById('houses-message');
const housesList = document.getElementById('houses-list');
const invitesSection = document.getElementById('invites');
const invitesCount = document.getElementById('invites-count');
const invitesList = document.getElementById('invites-list');
const confirmBox = document.getElementById('confirm-dialog');
const confirmTitle = document.getElementById('confirm-title');
const confirmMessage = document.getElementById('confirm-message');
const confirmCancel = document.getElementById('confirm-cancel');
const confirmOk = document.getElementById('confirm-ok');

// the in-app "are you sure?" popup, used for every confirmation; resolves true only if the
// confirm button was pressed. escape, the cancel button or a click outside all count as no
function confirmDialog(title, message, okLabel, cancelLabel = 'cancel') {
    confirmTitle.textContent = title;
    confirmMessage.textContent = message;
    confirmOk.textContent = okLabel;
    confirmCancel.textContent = cancelLabel;
    confirmBox.returnValue = '';
    return new Promise((resolve) => {
        confirmBox.addEventListener('close', () => resolve(confirmBox.returnValue === 'ok'), { once: true });
        confirmBox.showModal();
        // the safe choice gets focus, so a stray enter doesn't decline
        confirmCancel.focus();
    });
}

confirmBox.addEventListener('click', (event) => {
    if (event.target === confirmBox) confirmBox.close('cancel');
});
const addHouse = document.getElementById('add-house');
const addHouseLink = document.getElementById('add-house-link');
const houseForm = document.getElementById('house-form');
const houseNameInput = document.getElementById('house-name');
const houseError = document.getElementById('house-error');
const houseSubmit = document.getElementById('house-submit');
const houseTitle = document.getElementById('house-title');
const houseBadge = document.getElementById('house-badge');
const houseMessage = document.getElementById('house-message');
const houseActions = document.getElementById('house-actions');
const membersSection = document.getElementById('members');
const membersTitle = document.getElementById('members-title');
const membersCount = document.getElementById('members-count');
const addMemberLink = document.getElementById('add-member-link');
const memberForm = document.getElementById('member-form');
const memberNameInput = document.getElementById('member-name');
const memberError = document.getElementById('member-error');
const memberResults = document.getElementById('member-results');
const memberNote = document.getElementById('member-note');
const membersToggle = document.getElementById('members-toggle');
const membersStack = document.getElementById('members-stack');
const membersList = document.getElementById('members-list');

// the signed-in user, once we know who they are
let currentUser = null;

const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

function showView(view) {
    const views = [loadingView, usernameView, welcomeView, newHouseView, houseView];
    const previous = views.find((v) => !v.hidden);
    const logoWasHidden = brandHeader.hidden;
    for (const v of views) {
        v.hidden = v !== view;
    }
    // the house page has its own back button in place of the logo
    brandHeader.hidden = view === houseView;
    if (view === previous) return;
    const back = view === welcomeView && (previous === houseView || previous === newHouseView);
    enterView(view, back, logoWasHidden && !brandHeader.hidden);
}

// page transition: the new page fades in while drifting up a little (or down, going back home)
function enterView(view, back, logoAppears) {
    if (reduceMotion.matches) return;
    const from = back ? -14 : 14;
    view.animate(
        [{ opacity: 0, transform: `translateY(${from}px)` }, { opacity: 1, transform: 'none' }],
        { duration: 280, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' },
    );
    if (logoAppears) brandHeader.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200 });
}

// lists the user's pending invites (in their own section, only when there are any) and their houses;
// with no houses, the dashed add button stands in for the houses list
// loading placeholders: grey shapes with a light sweeping across, in place of what's loading
function skeleton(className, width) {
    const el = document.createElement('span');
    el.className = `sk ${className}`;
    if (width) el.style.width = `${width}px`;
    return el;
}

const SKELETON_WIDTHS = [140, 110, 160, 125];

function skeletonTiles(count) {
    return SKELETON_WIDTHS.slice(0, count).map((width, i) => {
        const tile = document.createElement('li');
        tile.className = 'tile sk-tile';
        tile.append(skeleton('sk-line', width));
        if (i === 0) tile.append(skeleton('sk-badge'));
        return tile;
    });
}

function skeletonRows(count) {
    return SKELETON_WIDTHS.slice(0, count).map((width) => {
        const row = document.createElement('li');
        row.append(skeleton('sk-circle'), skeleton('sk-line', width * 0.7), skeleton('sk-badge'));
        return row;
    });
}

// refresh: redraw in place after a change (like answering an invite), keeping the current tiles on
// screen until the new ones arrive, instead of flashing the loading skeleton
function showHouses(user, { refresh = false } = {}) {
    const email = encodeURIComponent(user.user_email);
    housesMessage.hidden = true;
    housesList.setAttribute('aria-busy', 'true');
    if (!refresh) {
        housesHead.hidden = false;
        addHouseLink.hidden = true;
        addHouse.hidden = true;
        housesList.replaceChildren(...skeletonTiles(3));
        invitesList.replaceChildren();
        invitesSection.hidden = true;
    }
    Promise.all([
        fetch(`/api/users/${email}/pending-houses`).then((res) => res.json()),
        fetch(`/api/users/${email}/houses`).then((res) => res.json()),
    ])
        .then(([pending, member]) => {
            invitesCount.textContent = pending.houses.length;
            invitesList.replaceChildren(...pending.houses.map(pendingTile));
            invitesSection.hidden = pending.houses.length === 0;
            const none = member.houses.length === 0;
            housesHead.hidden = none;
            addHouse.hidden = !none;
            addHouseLink.hidden = none;
            // houses you admin first; otherwise the api's order (the sort is stable)
            const isAdmin = (house) => user.administered_houses.includes(house.house_id);
            const houses = [...member.houses].sort((a, b) => isAdmin(b) - isAdmin(a));
            housesList.replaceChildren(...houses.map((house) => houseTile(house, user)));
        })
        .catch(() => {
            housesList.replaceChildren();
            housesMessage.textContent = "we couldn't load your houses, try refreshing.";
            housesMessage.hidden = false;
        })
        .finally(() => housesList.removeAttribute('aria-busy'));
}

function houseTile(house, user) {
    const tile = document.createElement('li');
    tile.className = 'tile house-tile';
    const head = document.createElement('div');
    head.className = 'tile-head';
    const link = document.createElement('a');
    link.href = `#/house/${house.house_id}`;
    const name = document.createElement('strong');
    name.textContent = house.house_name;
    link.append(name);
    head.append(link);
    if (user.administered_houses.includes(house.house_id)) {
        const badge = document.createElement('span');
        badge.className = 'badge';
        badge.textContent = 'admin';
        head.append(badge);
    }
    tile.append(head);
    return tile;
}

// an invite: the house can't be opened, only joined (tick) or declined (cross)
function pendingTile(house) {
    const tile = document.createElement('li');
    tile.className = 'tile';
    const head = document.createElement('div');
    head.className = 'tile-head';
    const name = document.createElement('strong');
    name.textContent = house.house_name;

    const actions = document.createElement('div');
    actions.className = 'invite-actions';
    const accept = document.createElement('button');
    accept.type = 'button';
    accept.className = 'invite-accept';
    accept.setAttribute('aria-label', `join ${house.house_name}`);
    accept.append(icon(TICK_ICON), 'join');
    const decline = document.createElement('button');
    decline.type = 'button';
    decline.className = 'invite-decline';
    decline.setAttribute('aria-label', `decline invite to ${house.house_name}`);
    decline.append(icon(CROSS_ICON));
    actions.append(accept, decline);

    head.append(name, actions);
    tile.append(head);

    const url = `/api/houses/${house.house_id}/pending/${encodeURIComponent(currentUser.user_email)}`;
    accept.onclick = () => answerInvite(house.house_id, `${url}/accept`, 'POST', true, [accept, decline]);
    decline.onclick = async () => {
        const sure = await confirmDialog(
            'decline invite?',
            `you won't join ${house.house_name}. an admin can invite you again later.`,
            'decline',
        );
        if (sure) answerInvite(house.house_id, url, 'DELETE', false, [accept, decline]);
    };
    return tile;
}

// accepts or declines an invite, keeps currentUser in step, then redraws the tiles
function answerInvite(houseId, url, method, accepted, buttons) {
    for (const b of buttons) b.disabled = true;
    housesMessage.hidden = true;
    fetch(url, { method })
        .then((res) => {
            if (!res.ok) throw new Error();
            currentUser.pending_houses = currentUser.pending_houses.filter((id) => id !== houseId);
            if (accepted) currentUser.houses.push(houseId);
            showHouses(currentUser, { refresh: true });
        })
        .catch(() => {
            for (const b of buttons) b.disabled = false;
            housesMessage.textContent = 'something went wrong, try again';
            housesMessage.hidden = false;
        });
}

function showWelcome() {
    const username = currentUser.user_name;
    const name = document.createElement('em');
    name.textContent = username;
    welcome.replaceChildren('welcome,', document.createElement('br'), name);
    avatar.textContent = username.charAt(0);
    showView(welcomeView);
    showHouses(currentUser);
}

// the form that asks for a unique house name and creates the house
function showNewHouse() {
    houseNameInput.value = '';
    houseError.textContent = '';
    showView(newHouseView);
    houseNameInput.focus();
}

houseForm.onsubmit = (event) => {
    event.preventDefault();
    const houseName = houseNameInput.value.trim();
    if (!houseName) {
        houseError.textContent = 'please enter a house name';
        return;
    }
    houseError.textContent = '';
    houseSubmit.disabled = true;
    // the api adds the creator as both a user and an admin of the new house
    fetch('/api/houses', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ house_name: houseName, user_email: currentUser.user_email }),
    })
        .then((res) => res.json().then((body) => ({ ok: res.ok, body })))
        .then(({ ok, body }) => {
            if (!ok) {
                houseError.textContent = body.error;
                return;
            }
            currentUser.houses.push(body.house_id);
            currentUser.administered_houses.push(body.house_id);
            location.hash = `#/house/${body.house_id}`;
        })
        .catch(() => { houseError.textContent = 'something went wrong, try again'; })
        .finally(() => { houseSubmit.disabled = false; });
};

// how many avatars the members pill shows before switching to a "+n"
const STACK_MAX = 4;

// the house being shown, with its members' and pending invitees' user rows and its admins' emails
let currentHouse = null;
// the open "⋯" menu on a member row, if any
let openMenu = null;

// an initial in a circle, its shade picked from the username so it stays the same everywhere
function memberAvatar(user) {
    const el = document.createElement('div');
    el.className = 'avatar';
    let hash = 0;
    for (const ch of user.user_name) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
    if (hash % 4) el.classList.add(`c${hash % 4}`);
    el.textContent = user.user_name.charAt(0);
    return el;
}

function icon(path) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    svg.innerHTML = path;
    return svg;
}

const DOTS_ICON = '<g fill="currentColor"><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/></g>';
const SHIELD_ICON = '<path fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" d="M12 3 4 6v6c0 4.5 3.4 8 8 9 4.6-1 8-4.5 8-9V6z"/>';
const TICK_ICON = '<path fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" d="M5 12.5l4.5 4.5L19 7.5"/>';
const CROSS_ICON = '<path fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" d="M6 6l12 12M18 6 6 18"/>';
const DOOR_ICON = '<path fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4M9 16l-4-4 4-4M5 12h11"/>';
const BIN_ICON = '<path fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>';

function closeMenu() {
    if (!openMenu) return;
    openMenu.button.setAttribute('aria-expanded', 'false');
    openMenu.menu.remove();
    openMenu = null;
}

// the admin-only menu on another member's row
function toggleMenu(button, member) {
    const wasOpen = openMenu && openMenu.button === button;
    closeMenu();
    if (wasOpen) return;

    const isAdmin = currentHouse.admins.includes(member.user_email);
    const email = encodeURIComponent(member.user_email);
    const menu = document.createElement('div');
    menu.className = 'member-menu';
    menu.setAttribute('role', 'menu');

    if (isPending(member)) {
        const cancelItem = document.createElement('button');
        cancelItem.type = 'button';
        cancelItem.className = 'danger';
        cancelItem.setAttribute('role', 'menuitem');
        cancelItem.append(icon(BIN_ICON), 'cancel invite');
        cancelItem.onclick = async () => {
            closeMenu();
            const sure = await confirmDialog(
                'cancel invite?',
                `${member.user_name} won't be able to join ${currentHouse.name} unless you invite them again.`,
                'cancel invite',
                'keep invite',
            );
            if (sure) changeMembers(`/api/houses/${currentHouse.id}/pending/${email}`, { method: 'DELETE' });
        };
        menu.append(cancelItem);
        button.after(menu);
        button.setAttribute('aria-expanded', 'true');
        openMenu = { button, menu };
        cancelItem.focus();
        return;
    }

    const adminItem = document.createElement('button');
    adminItem.type = 'button';
    adminItem.setAttribute('role', 'menuitem');
    adminItem.append(icon(SHIELD_ICON), isAdmin ? 'remove admin' : 'make admin');
    adminItem.onclick = () => {
        closeMenu();
        if (isAdmin) {
            changeMembers(`/api/houses/${currentHouse.id}/admins/${email}`, { method: 'DELETE' });
        } else {
            changeMembers(`/api/houses/${currentHouse.id}/admins`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_email: member.user_email }),
            });
        }
    };

    const removeItem = document.createElement('button');
    removeItem.type = 'button';
    removeItem.className = 'danger';
    removeItem.setAttribute('role', 'menuitem');
    removeItem.append(icon(BIN_ICON), 'remove from house');
    removeItem.onclick = async () => {
        closeMenu();
        const sure = await confirmDialog(
            'remove member?',
            `${member.user_name} will lose access to ${currentHouse.name}. you can invite them again later.`,
            'remove',
        );
        if (sure) changeMembers(`/api/houses/${currentHouse.id}/users/${email}`, { method: 'DELETE' });
    };

    menu.append(adminItem, removeItem);
    button.after(menu);
    button.setAttribute('aria-expanded', 'true');
    openMenu = { button, menu };
    adminItem.focus();
}

// the "⋯" menu beside the house name; the last admin can't leave, so their item is disabled with the reason
function toggleHouseMenu() {
    const wasOpen = openMenu && openMenu.button === houseActions;
    closeMenu();
    if (wasOpen) return;

    const me = currentUser.user_email;
    const lastAdmin = currentHouse.admins.length === 1 && currentHouse.admins[0] === me;
    const menu = document.createElement('div');
    menu.className = 'member-menu house-menu';
    menu.setAttribute('role', 'menu');

    const leaveItem = document.createElement('button');
    leaveItem.type = 'button';
    leaveItem.setAttribute('role', 'menuitem');
    leaveItem.append(icon(DOOR_ICON), 'leave house');
    menu.append(leaveItem);

    if (lastAdmin) {
        leaveItem.disabled = true;
        const note = document.createElement('p');
        note.className = 'menu-note';
        note.id = 'leave-note';
        note.textContent = "you're the only admin. make someone else admin first.";
        leaveItem.setAttribute('aria-describedby', note.id);
        menu.append(note);
    } else {
        leaveItem.className = 'danger';
        leaveItem.onclick = async () => {
            closeMenu();
            const sure = await confirmDialog(
                'leave house?',
                `you'll lose access to ${currentHouse.name}. an admin can invite you again later.`,
                'leave',
            );
            if (sure) leaveHouse();
        };
    }

    houseActions.after(menu);
    houseActions.setAttribute('aria-expanded', 'true');
    openMenu = { button: houseActions, menu };
    if (!lastAdmin) leaveItem.focus();
}

// removes you from the house, then goes home; the server also refuses if you're the last admin
function leaveHouse() {
    houseMessage.hidden = true;
    const email = encodeURIComponent(currentUser.user_email);
    fetch(`/api/houses/${currentHouse.id}/users/${email}`, { method: 'DELETE' })
        .then((res) => res.json().catch(() => ({})).then((body) => ({ ok: res.ok, body })))
        .then(({ ok, body }) => {
            if (!ok) {
                showHouseError(body.error || 'something went wrong, try again');
                return;
            }
            location.hash = '#/';
        })
        .catch(() => showHouseError('something went wrong, try again'));
}

houseActions.onclick = toggleHouseMenu;

document.addEventListener('click', (event) => {
    if (openMenu && !openMenu.menu.contains(event.target) && !openMenu.button.contains(event.target)) {
        closeMenu();
    }
});

document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && openMenu) {
        const { button } = openMenu;
        closeMenu();
        button.focus();
    }
});

function memberRow(member, viewerIsAdmin) {
    const isYou = member.user_email === currentUser.user_email;
    const isAdmin = currentHouse.admins.includes(member.user_email);
    const pending = isPending(member);
    const row = document.createElement('li');
    if (pending) row.className = 'pending';

    const who = document.createElement('div');
    who.className = 'who';
    const name = document.createElement('strong');
    name.textContent = member.user_name;
    who.append(name);
    if (isYou) {
        const you = document.createElement('span');
        you.className = 'you';
        you.textContent = ' (you)';
        who.append(you);
    }

    const badge = document.createElement('span');
    badge.className = isAdmin ? 'badge' : 'badge plain';
    badge.textContent = pending ? 'invited' : isAdmin ? 'admin' : 'member';

    row.append(memberAvatar(member), who, badge);

    if (viewerIsAdmin && !isYou) {
        const actions = document.createElement('button');
        actions.type = 'button';
        actions.className = 'member-actions';
        actions.setAttribute('aria-label', `manage ${member.user_name}`);
        actions.setAttribute('aria-haspopup', 'menu');
        actions.setAttribute('aria-expanded', 'false');
        actions.append(icon(DOTS_ICON));
        actions.onclick = () => toggleMenu(actions, member);
        row.append(actions);
    } else if (viewerIsAdmin) {
        const spacer = document.createElement('span');
        spacer.className = 'member-spacer';
        row.append(spacer);
    }
    return row;
}

function isPending(user) {
    return currentHouse.pending.some((p) => p.user_email === user.user_email);
}

// you first, then admins, then everyone else, each alphabetically
function memberOrder(a, b) {
    const rank = (m) => (m.user_email === currentUser.user_email ? 0 : currentHouse.admins.includes(m.user_email) ? 1 : 2);
    return rank(a) - rank(b) || a.user_name.localeCompare(b.user_name);
}

function renderMembers() {
    const members = [...currentHouse.members].sort(memberOrder);
    const viewerIsAdmin = currentHouse.admins.includes(currentUser.user_email);

    houseBadge.hidden = !viewerIsAdmin;
    // only admins invite; this just hides the ui, the server doesn't check yet (issue: server-side checks)
    addMemberLink.hidden = !viewerIsAdmin;
    if (!viewerIsAdmin) memberForm.hidden = true;
    membersTitle.textContent = `members (${members.length})`;
    membersCount.textContent = members.length === 1 ? '1 member' : `${members.length} members`;

    const shown = members.length > STACK_MAX ? members.slice(0, STACK_MAX - 1) : members;
    membersStack.replaceChildren(...shown.map(memberAvatar));
    if (members.length > shown.length) {
        const more = document.createElement('div');
        more.className = 'avatar more';
        more.textContent = `+${members.length - shown.length}`;
        membersStack.append(more);
    }

    // only admins see who's been invited; they're listed after the members
    const pending = viewerIsAdmin
        ? [...currentHouse.pending].sort((a, b) => a.user_name.localeCompare(b.user_name))
        : [];
    closeMenu();
    membersList.replaceChildren(...[...members, ...pending].map((m) => memberRow(m, viewerIsAdmin)));
    membersSection.classList.remove('loading');
    membersSection.setAttribute('aria-busy', 'false');
    houseActions.parentElement.hidden = false;
    membersToggle.disabled = false;
    membersSection.hidden = false;
}

// on phones the pill opens and closes the list; on desktop it's hidden and the list is always open
function setMembersOpen(open) {
    membersToggle.setAttribute('aria-expanded', String(open));
    membersSection.classList.toggle('open', open);
}

membersToggle.onclick = () => setMembersOpen(!membersSection.classList.contains('open'));

// the house name as a headline, its last word in the accent colour
function showHouseTitle(name) {
    const split = name.lastIndexOf(' ');
    const last = document.createElement('em');
    last.textContent = name.slice(split + 1);
    houseTitle.replaceChildren(name.slice(0, split + 1), last);
}

// fetches the house, its members and its invites, then redraws; resolves false if the house is gone.
// anyone who isn't a member (including a pending invitee) is sent back home
function loadHouse(houseId) {
    return Promise.all([
        fetch(`/api/houses/${houseId}`),
        fetch(`/api/houses/${houseId}/users`),
        fetch(`/api/houses/${houseId}/pending`),
    ]).then(async ([houseRes, usersRes, pendingRes]) => {
        if (!houseRes.ok) return false;
        const house = await houseRes.json();
        if (!house.house_users.includes(currentUser.user_email)) {
            location.replace('#/');
            return true;
        }
        const { users } = await usersRes.json();
        const { users: pending } = await pendingRes.json();
        // the user may have moved on to another page while this was loading
        if (location.hash !== `#/house/${houseId}`) return true;
        currentHouse = { id: houseId, name: house.house_name, admins: house.house_admins, members: users, pending };
        showHouseTitle(house.house_name);
        renderMembers();
        return true;
    });
}

function showHouseError(text) {
    houseMessage.textContent = text;
    houseMessage.hidden = false;
}

// runs an add/remove/admin change against the api, then reloads the members
function changeMembers(url, options) {
    houseMessage.hidden = true;
    return fetch(url, options)
        .then((res) => res.json().catch(() => ({})).then((body) => ({ ok: res.ok, body })))
        .then(({ ok, body }) => {
            if (!ok) {
                showHouseError(body.error || 'something went wrong, try again');
                return;
            }
            return loadHouse(currentHouse.id);
        })
        .catch(() => showHouseError('something went wrong, try again'));
}

addMemberLink.onclick = (event) => {
    event.preventDefault();
    memberForm.hidden = !memberForm.hidden;
    if (!memberForm.hidden) {
        memberNameInput.value = '';
        memberError.textContent = '';
        showResults([], '');
        memberNameInput.focus();
    }
};

// the latest lookup's usernames and search text, so the results can be redrawn after an invite
let lookup = { names: [], query: '' };
let lookupTimer = null;
let lookupSeq = 0;

// waits for a short pause in typing before searching, so each keystroke isn't a request
memberNameInput.oninput = () => {
    clearTimeout(lookupTimer);
    memberError.textContent = '';
    lookupTimer = setTimeout(findUsers, 200);
};

function findUsers() {
    const query = memberNameInput.value.trim();
    const seq = ++lookupSeq;
    if (!query) {
        showResults([], '');
        return;
    }
    fetch(`/api/usernames?search=${encodeURIComponent(query)}`)
        .then((res) => res.json())
        .then(({ usernames }) => {
            // a slower, older search mustn't overwrite a newer one
            if (seq === lookupSeq) showResults(usernames, query);
        })
        .catch(() => {
            if (seq === lookupSeq) memberError.textContent = 'something went wrong, try again';
        });
}

// "member" or "invited" if this username already belongs to the house, otherwise null
function houseStatus(name) {
    if (currentHouse.members.some((m) => m.user_name === name)) return 'member';
    if (currentHouse.pending.some((p) => p.user_name === name)) return 'invited';
    return null;
}

function showResults(names, query) {
    lookup = { names, query };
    memberResults.replaceChildren(...names.map(resultRow));
    memberResults.hidden = names.length === 0;
    memberNote.textContent = `no one called "${query}"`;
    memberNote.hidden = !query || names.length > 0;
}

// a found user: invite button, or their status if they're already in the house
function resultRow(name) {
    const row = document.createElement('li');
    row.className = 'lookup-result';
    const who = document.createElement('strong');
    who.textContent = name;
    row.append(memberAvatar({ user_name: name }), who);

    const status = houseStatus(name);
    if (status) {
        const badge = document.createElement('span');
        badge.className = 'badge plain';
        badge.textContent = status;
        row.append(badge);
    } else {
        const invite = document.createElement('button');
        invite.type = 'button';
        invite.className = 'lookup-invite';
        invite.textContent = 'invite';
        invite.setAttribute('aria-label', `invite ${name}`);
        invite.onclick = () => sendInvite(name, invite);
        row.append(invite);
    }
    return row;
}

// invites the user, then reloads the house so their row reads "invited" (and admins see them in the list)
function sendInvite(name, button) {
    button.disabled = true;
    memberError.textContent = '';
    fetch(`/api/houses/${currentHouse.id}/users`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_name: name }),
    })
        .then((res) => res.json().catch(() => ({})).then((body) => ({ ok: res.ok, body })))
        .then(({ ok, body }) => {
            if (!ok) {
                memberError.textContent = body.error || 'something went wrong, try again';
                button.disabled = false;
                return;
            }
            return loadHouse(currentHouse.id).then(() => showResults(lookup.names, lookup.query));
        })
        .catch(() => {
            memberError.textContent = 'something went wrong, try again';
            button.disabled = false;
        });
}

// enter invites the user whose name matches exactly, if they can be invited
memberForm.onsubmit = (event) => {
    event.preventDefault();
    const exact = [...memberResults.querySelectorAll('.lookup-invite')]
        .find((b) => b.previousElementSibling.textContent === memberNameInput.value.trim());
    if (exact) exact.click();
};

// a house's name and its members
function showHouse(houseId) {
    currentHouse = null;
    houseBadge.hidden = true;
    houseMessage.hidden = true;
    memberForm.hidden = true;
    setMembersOpen(false);
    showHouseLoading(true);
    showView(houseView);
    loadHouse(houseId)
        .then((found) => {
            if (!found) {
                showHouseLoading(false);
                houseTitle.textContent = 'not found';
            }
        })
        .catch(() => {
            showHouseLoading(false);
            showHouseError("we couldn't load this house, try refreshing.");
        });
}

// skeletons for the house name and members until loadHouse fills them in (renderMembers ends it).
// on phones the members pill gets them too, so the page doesn't jump when the list collapses into it
function showHouseLoading(loading) {
    membersSection.classList.toggle('loading', loading);
    membersSection.setAttribute('aria-busy', String(loading));
    houseActions.parentElement.hidden = loading;
    membersToggle.disabled = loading;
    if (loading) {
        houseTitle.replaceChildren(skeleton('sk-title'));
        addMemberLink.hidden = true;
        membersTitle.textContent = 'members';
        membersStack.replaceChildren(skeleton('sk-circle'), skeleton('sk-circle'), skeleton('sk-circle'));
        membersCount.replaceChildren(skeleton('sk-line', 64));
        membersList.replaceChildren(...skeletonRows(4));
        membersSection.hidden = false;
    } else {
        houseTitle.textContent = '';
        membersSection.hidden = true;
    }
}

// the url hash picks the page: none is home, #/new-house, #/house/<id>
function route() {
    if (!currentUser) return;
    const house = location.hash.match(/^#\/house\/(\d+)$/);
    if (location.hash === '#/new-house') {
        showNewHouse();
    } else if (house) {
        showHouse(Number(house[1]));
    } else {
        showWelcome();
    }
}

window.addEventListener('hashchange', route);

function startApp(user) {
    currentUser = user;
    route();
}

// checks the user db for this email; if there's no user yet, shows the username
// field and creates the user when it's submitted
function ensureUser(email) {
    fetch(`/api/users/${encodeURIComponent(email)}`).then((res) => {
        if (res.ok) {
            res.json().then((user) => startApp(user));
            return;
        }

        showView(usernameView);
        usernameInput.focus();
        form.onsubmit = (event) => {
            event.preventDefault();
            const username = usernameInput.value.trim();
            if (!username) {
                usernameError.textContent = 'please enter a username';
                return;
            }
            usernameError.textContent = '';
            usernameSubmit.disabled = true;
            fetch('/api/users', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_email: email, user_name: username }),
            })
                .then((created) => {
                    if (created.ok) {
                        created.json().then((user) => startApp(user));
                    } else {
                        created.json().then((err) => { usernameError.textContent = err.error; });
                    }
                })
                .catch(() => { usernameError.textContent = 'something went wrong, try again'; })
                .finally(() => { usernameSubmit.disabled = false; });
        };
    });
}

if (location.hostname !== 'localhost') {
    fetch('/api/whoami')
        .then((res) => res.json())
        .then((data) => ensureUser(data.email));
}
